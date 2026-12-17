"""Render one agent Markdown packet for cross-test review."""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
from itertools import combinations
from pathlib import Path
import re
from typing import Collection, Mapping, Sequence

from jinja2 import Environment, StrictUndefined, Template

from ..indexing_test_functions.extract_tests_from_file import extract_tests_from_file


_TEMPLATE_PATH = "agentic_linter/test_relationship_review.agent.md.j2"
_DEFAULT_ARTIFACT_ROOT = Path("tests") / "agentic_review_artifacts"
_ARTIFACT_NAME = "cross_test_review.agent.md"
_PAIR_CLASSIFICATION_ROW_PATTERN = re.compile(
    r"^(\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|)\s*"
    r"(pending|yes|no)\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|$",
    re.MULTILINE,
)


def _completed_relationships(packet: Path) -> set[frozenset[str]]:
    """Return pairs with a completed classification and review evidence."""
    table = packet.read_text(encoding="utf-8").rsplit("## Requirement Pair Classifications", 1)[-1]
    completed = set()
    for _, first, second, overlap, kind, notes in _PAIR_CLASSIFICATION_ROW_PATTERN.findall(table):
        if not notes or notes == "Replace with classification evidence.":
            continue
        if (overlap == "no" and kind == "Not Applicable") or (
            overlap == "yes" and kind in {
                "Happy/Failure Path Difference", "Scenario Difference", "Module Difference"
            }
        ):
            completed.add(frozenset((first, second)))
    return completed


def render_cross_test_agent_md_file(
    test_file_paths: Sequence[Path],
    repo_root: Path,
    artifact_root: Path | None = None,
    *,
    pending_test_identifiers: Collection[str] | None = None,
    changed_relationships: Mapping[str, set[str]] | None = None,
) -> Path:
    """Write one review packet for relationships involving pending tests."""

    root = Path(repo_root).resolve()
    artifact_path = root / (artifact_root or _DEFAULT_ARTIFACT_ROOT) / _ARTIFACT_NAME
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(
        _render_cross_test_agent_md(
            test_file_paths,
            root,
            pending_test_identifiers=pending_test_identifiers,
            changed_relationships=changed_relationships,
        ),
        encoding="utf-8",
    )
    return artifact_path


def cross_test_agent_md_file_is_stale(
    test_file_paths: Sequence[Path],
    repo_root: Path,
    artifact_root: Path | None = None,
    *,
    pending_test_identifiers: Collection[str] | None = None,
    changed_relationships: Mapping[str, set[str]] | None = None,
) -> bool:
    """Return whether embedded criteria or test docstrings differ from current input."""

    root = Path(repo_root).resolve()
    artifact_path = root / (artifact_root or _DEFAULT_ARTIFACT_ROOT) / _ARTIFACT_NAME
    if not artifact_path.exists():
        return True
    current_scope = _relationship_review_input_scope(
        artifact_path.read_text(encoding="utf-8")
    )
    expected_scope = _relationship_review_input_scope(
        _render_cross_test_agent_md(
            test_file_paths,
            root,
            pending_test_identifiers=pending_test_identifiers,
            changed_relationships=changed_relationships,
        )
    )
    return current_scope != expected_scope


def _render_cross_test_agent_md(
    test_file_paths: Sequence[Path],
    repo_root: Path,
    *,
    pending_test_identifiers: Collection[str] | None = None,
    changed_relationships: Mapping[str, set[str]] | None = None,
) -> str:
    scope = _build_cross_test_review_scope(test_file_paths, repo_root)
    test_docstrings = [
        (test.identifier, test.docstring or "<missing test docstring>")
        for relative_path in scope
        for test in extract_tests_from_file(repo_root / relative_path, repo_root)
    ]
    return _render_test_relationship_docstrings_agent_md(
        test_docstrings,
        pending_test_identifiers=pending_test_identifiers,
        changed_relationships=changed_relationships,
    )


def _render_test_relationship_docstrings_agent_md(
    test_docstrings: Sequence[tuple[str, str]],
    *,
    pending_test_identifiers: Collection[str] | None = None,
    changed_relationships: Mapping[str, set[str]] | None = None,
) -> str:
    """Render one test-relationship packet containing identifiers and docstrings."""

    pending = None if pending_test_identifiers is None else set(pending_test_identifiers)
    changes = changed_relationships or {}
    if changes and not pending:
        involved = set(changes).union(*changes.values())
        test_docstrings = [item for item in test_docstrings if item[0] in involved]
    tests = [
        {
            "identifier": identifier,
            "docstring": docstring,
        }
        for identifier, docstring in test_docstrings
    ]
    test_pairs = [
        {"first_identifier": first, "second_identifier": second}
        for first, second in combinations((key for key, _ in test_docstrings), 2)
        if pending is None
        or first in pending
        or second in pending
        or second in changes.get(first, ())
        or first in changes.get(second, ())
    ]
    return (
        _test_relationship_review_template()
        .render(tests=tests, test_pairs=test_pairs)
        .rstrip()
        + "\n"
    )


def _relationship_review_input_scope(text: str) -> str:
    """Return criteria and docstrings without editable review results."""

    return _PAIR_CLASSIFICATION_ROW_PATTERN.sub(
        r"\1 pending | pending | Replace with classification evidence. |",
        text,
    )


def _build_cross_test_review_scope(
    test_file_paths: Sequence[Path],
    repo_root: Path,
) -> list[str]:
    """Return unique repository-relative test paths in input order."""

    repo_root = Path(repo_root).resolve()
    scope: list[str] = []
    seen: set[Path] = set()
    for supplied_path in test_file_paths:
        absolute_path = Path(supplied_path)
        if not absolute_path.is_absolute():
            absolute_path = repo_root / absolute_path
        absolute_path = absolute_path.resolve()
        try:
            relative_path = absolute_path.relative_to(repo_root)
        except ValueError as error:
            raise ValueError(
                f"cross-test review path is outside the repository: {supplied_path}"
            ) from error
        if not absolute_path.is_file():
            raise ValueError(f"cross-test review file does not exist: {relative_path}")
        if relative_path in seen:
            continue
        seen.add(relative_path)
        scope.append(relative_path.as_posix())
    if not scope:
        raise ValueError("cross-test review requires at least one test file")
    return scope


@lru_cache(maxsize=1)
def _test_relationship_review_template() -> Template:
    template_source = files("agentic_devkit.tdd_lint").joinpath(_TEMPLATE_PATH).read_text(
        encoding="utf-8"
    )
    environment = Environment(
        autoescape=False,
        keep_trailing_newline=True,
        undefined=StrictUndefined,
    )
    return environment.from_string(template_source)
