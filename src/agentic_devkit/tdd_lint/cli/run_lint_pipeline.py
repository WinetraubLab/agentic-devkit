"""Coordinate test discovery, linting, and agent-review proof checks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from ..agentic_linter.build_manifest_from_agent_md_files import (
    build_manifest_from_agent_md_files,
    _find_tests_requiring_agent_review,
    _passing_reviews,
)
from ..agentic_linter.coverage_changes import coverage_changes
from ..agentic_linter.determine_agent_md_status import (
    _agent_md_file_is_stale,
    _test_content_sha256,
)
from ..agentic_linter.map_test_function_to_agent_md_file import (
    map_test_function_to_agent_md_file,
)
from ..agentic_linter.render_agent_md_file import render_agent_md_file
from ..agentic_linter.render_cross_test_agent_md_file import (
    _completed_relationships,
    cross_test_agent_md_file_is_stale,
    render_cross_test_agent_md_file,
)
from ..conventional_linter.check_file_docstring_term_count import (
    check_file_docstring_term_count,
)
from ..conventional_linter.check_test_module_contract import (
    check_test_module_contract,
)
from ..conventional_linter.run_conventional_linter import (
    LintIssue,
    run_conventional_linter,
)
from ..indexing_test_functions.discover_test_files import discover_test_files
from ..indexing_test_functions.extracted_test_record import ExtractedTestRecord
from ..indexing_test_functions.extract_tests_from_file import extract_tests_from_file


@dataclass(frozen=True)
class LintPipelineResult:
    """Files, issues, and optional manifest output produced by one lint run."""

    files: tuple[Path, ...]
    issues: tuple[LintIssue, ...]
    recorded_manifest_path: Path | None = None
    recorded_count: int = 0
    generated_artifacts: tuple[Path, ...] = ()


@dataclass(frozen=True)
class _ReviewPlan:
    pending: dict[Path, list[ExtractedTestRecord]]
    approved: dict[str, dict[str, str]]
    singles: set[str]
    relationships: dict[str, set[str]]


def _pending_reviews(
    tests_by_file: Mapping[Path, Sequence[ExtractedTestRecord]],
    root: Path,
    artifact_root: Path,
    manifest_path: Path | None,
    force_fresh: bool,
) -> _ReviewPlan:
    approved = {} if force_fresh else _passing_reviews(root, manifest_path)
    pending = _find_tests_requiring_agent_review(
        tests_by_file, root, tests_by_file=tests_by_file, approved=approved,
    )
    identifiers = {test.identifier for tests in tests_by_file.values() for test in tests}
    changes = coverage_changes(pending, approved, identifiers, root, artifact_root)
    singles = {test.identifier for tests in pending.values() for test in tests} - changes.keys()
    return _ReviewPlan(pending, approved, singles, changes)


def run_lint_pipeline(
    *,
    repo_root: Path,
    test_root: Path = Path("tests"),
    paths: Sequence[str] = (),
    force_fresh: bool = False,
    manifest_path: Path | None = None,
) -> LintPipelineResult:
    """Lint tests that do not have current passing manifest proof."""

    root = Path(repo_root).resolve()
    resolved_test_root = _resolve_test_root(root, test_root)
    artifact_root = resolved_test_root / "agentic_review_artifacts"
    files = _selected_test_files(root, resolved_test_root, paths)
    tests_by_file, issues = _extract_tests(files, root)
    if issues:
        return LintPipelineResult(files=tuple(files), issues=tuple(issues))
    review_files = [test_file for test_file in files if tests_by_file.get(test_file.resolve())]
    issues.extend(_run_conventional_checks(tests_by_file, root))
    if issues:
        return LintPipelineResult(files=tuple(files), issues=tuple(issues))
    plan = _pending_reviews(
        tests_by_file, root, artifact_root, manifest_path, force_fresh,
    )
    reviewed = set()
    cross_packet = artifact_root / "cross_test_review.agent.md"
    if plan.relationships and not cross_test_agent_md_file_is_stale(
        review_files, root, artifact_root,
        pending_test_identifiers=plan.singles, changed_relationships=plan.relationships,
    ):
        reviewed = _completed_relationships(cross_packet)
    refreshed = []
    ready_by_file: dict[Path, list[ExtractedTestRecord]] = {}
    for path, tests in plan.pending.items():
        ready_by_file[path] = []
        for test in tests:
            key = test.identifier
            if key in plan.singles:
                issue = _missing_required_artifact_issue(path, test, root, artifact_root)
                if issue:
                    issues.append(issue)
                else:
                    ready_by_file[path].append(test)
            elif all(frozenset((key, peer)) in reviewed for peer in plan.relationships[key]):
                refreshed.append({**plan.approved[key], "source_sha256": _test_content_sha256(test.source)})
            else:
                issues.append(LintIssue(
                    path=_relative_path(cross_packet, root),
                    test_name=test.name,
                    line=1,
                    rule="agent_review_not_run",
                    message="Complete the updated Similar Coverage relationship review.",
                ))
    ready_files = [path for path, tests in ready_by_file.items() if tests]
    recorded_manifest_path: Path | None = None
    recorded_count = 0
    if ready_files or refreshed:
        manifest, recorded_count, review_issues = build_manifest_from_agent_md_files(
            ready_files,
            root,
            manifest_path=manifest_path,
            artifact_root=artifact_root,
            tests_by_file=ready_by_file,
            preserve_unselected_tests=True,
            refreshed_records=refreshed,
        )
        issues.extend(review_issues)
        if recorded_count:
            recorded_manifest_path = manifest

    return LintPipelineResult(
        files=tuple(files),
        issues=tuple(issues),
        recorded_manifest_path=recorded_manifest_path,
        recorded_count=recorded_count,
    )


def create_agent_md_files(
    *,
    repo_root: Path,
    test_root: Path = Path("tests"),
    paths: Sequence[str] = (),
    force_fresh: bool = False,
    manifest_path: Path | None = None,
) -> LintPipelineResult:
    """Create review packets for tests without current manifest proof."""

    root = Path(repo_root).resolve()
    resolved_test_root = _resolve_test_root(root, test_root)
    artifact_root = resolved_test_root / "agentic_review_artifacts"
    files = _selected_test_files(root, resolved_test_root, paths)
    tests_by_file, issues = _extract_tests(files, root)
    if issues:
        return LintPipelineResult(files=tuple(files), issues=tuple(issues))
    review_files = [test_file for test_file in files if tests_by_file.get(test_file.resolve())]
    issues.extend(_run_conventional_checks(tests_by_file, root))
    if issues:
        return LintPipelineResult(files=tuple(files), issues=tuple(issues))
    plan = _pending_reviews(tests_by_file, root, artifact_root, manifest_path, force_fresh)
    _remove_obsolete_single_test_agent_md_files(
        artifact_root, root, files, plan.pending, remove_all=not paths,
    )

    generated: list[Path] = []
    for test_file, tests in plan.pending.items():
        for test in tests:
            if test.identifier not in plan.singles:
                continue
            artifact_path = map_test_function_to_agent_md_file(
                test_file,
                root,
                artifact_root,
                test.name,
            )
            if (
                force_fresh
                or not artifact_path.exists()
                or _agent_md_file_is_stale(test.source, artifact_path)
            ):
                generated.append(render_agent_md_file(test_file, test, root, artifact_root))
    if plan.singles or plan.relationships:
        if force_fresh or cross_test_agent_md_file_is_stale(
            review_files, root, artifact_root,
            pending_test_identifiers=plan.singles, changed_relationships=plan.relationships,
        ):
            generated.append(render_cross_test_agent_md_file(
                review_files, root, artifact_root,
                pending_test_identifiers=plan.singles, changed_relationships=plan.relationships,
            ))
    elif not paths:
        (artifact_root / "cross_test_review.agent.md").unlink(missing_ok=True)
    return LintPipelineResult(
        files=tuple(files),
        issues=(),
        generated_artifacts=tuple(generated),
    )


def _remove_obsolete_single_test_agent_md_files(
    artifact_root: Path,
    repo_root: Path,
    selected_files: Sequence[Path],
    tests_by_file: Mapping[Path, Sequence[ExtractedTestRecord]],
    *,
    remove_all: bool,
) -> None:
    if not artifact_root.exists():
        return
    current_artifacts = {
        map_test_function_to_agent_md_file(
            test_file,
            repo_root,
            artifact_root,
            test.name,
        ).resolve()
        for test_file, tests in tests_by_file.items()
        for test in tests
    }
    selected_prefixes = tuple(
        f"{Path(test_file).stem}__" for test_file in selected_files
    )
    for artifact_path in artifact_root.glob("*.agent.md"):
        if artifact_path.name == "cross_test_review.agent.md":
            continue
        if artifact_path.resolve() in current_artifacts:
            continue
        if remove_all or artifact_path.name.startswith(selected_prefixes):
            artifact_path.unlink()


def _run_conventional_checks(
    tests_by_file: Mapping[Path, Sequence[ExtractedTestRecord]],
    repo_root: Path,
) -> list[LintIssue]:
    issues: list[LintIssue] = []
    for file_tests in tests_by_file.values():
        if file_tests:
            issues.extend(check_test_module_contract(file_tests, repo_root))
            issues.extend(check_file_docstring_term_count(file_tests[0]))
        for test in file_tests:
            issues.extend(run_conventional_linter(test))
    return issues


def _resolve_test_root(repo_root: Path, test_root: Path) -> Path:
    path = Path(test_root)
    if not path.is_absolute():
        path = repo_root / path
    path = path.resolve()
    if not path.is_relative_to(repo_root):
        raise ValueError(f"test root is outside repository: {path}")
    return path


def _selected_test_files(
    repo_root: Path,
    test_root: Path,
    paths: Sequence[str],
) -> list[Path]:
    if paths:
        return discover_test_files(repo_root, mode="requested", paths=paths)
    return discover_test_files(repo_root, mode="all", test_root=test_root)


def _extract_tests(
    files: Sequence[Path],
    repo_root: Path,
) -> tuple[dict[Path, list[ExtractedTestRecord]], list[LintIssue]]:
    tests_by_file: dict[Path, list[ExtractedTestRecord]] = {}
    issues: list[LintIssue] = []
    for test_file in sorted({Path(path).resolve() for path in files}):
        try:
            tests = extract_tests_from_file(test_file, repo_root)
        except (OSError, SyntaxError) as error:
            issues.append(
                LintIssue(
                    path=_relative_path(test_file, repo_root),
                    test_name="<module>",
                    line=1,
                    rule="parse_error",
                    message=f"could not parse test file: {error}",
                )
            )
            continue
        tests_by_file[test_file] = tests
    return tests_by_file, issues


def _missing_required_artifact_issue(
    test_file: Path,
    test: ExtractedTestRecord,
    repo_root: Path,
    artifact_root: Path,
) -> LintIssue | None:
    artifact_path = map_test_function_to_agent_md_file(
        test_file, repo_root, artifact_root, test.name,
    )
    if artifact_path.exists() and not _agent_md_file_is_stale(test.source, artifact_path):
        return None
    return LintIssue(
        path=_relative_path(artifact_path, repo_root),
        test_name=test.name,
        line=1,
        rule="missing_required_agent_md",
        message=(
            "required agent review packet is missing or stale for "
            f"`{_relative_path(test_file, repo_root)}`; "
            "run the `$run-tdd-linter` skill"
        ),
    )


def _relative_path(path: Path, repo_root: Path) -> Path:
    try:
        return path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return path
