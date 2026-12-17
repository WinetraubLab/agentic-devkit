"""Identify changes confined to documented test relationships."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Mapping, Sequence

from ..conventional_linter.run_conventional_linter import _is_field_line
from ..indexing_test_functions.extract_tests_from_file import extract_tests_from_file
from ..indexing_test_functions.extracted_test_record import ExtractedTestRecord
from .determine_agent_md_status import _test_content_sha256
from .map_test_function_to_agent_md_file import map_test_function_to_agent_md_file


_ENTRY = re.compile(r"^[ \t]*(?:\*[ \t]*)?- ", re.MULTILINE)


def _split_coverage(test: ExtractedTestRecord) -> tuple[str, str, str]:
    """Isolate only the real docstring field, preserving every other source byte."""
    lines = test.source.splitlines(keepends=True)
    doc = {i: lines[i].strip().removeprefix("*").strip() for i in test.docstring_lines}
    headers = [i for i, text in doc.items() if text == "Similar Coverage:"]
    if len(headers) != 1:
        return test.source, "", ""
    start = headers[0]
    end = start + 1
    while end in doc and not _is_field_line(doc[end]):
        end += 1
    while end > start + 1 and not doc[end - 1]:
        end -= 1
    if doc.get(start - 1) == "":
        start -= 1
    return "".join(lines[:start]), "".join(lines[start:end]), "".join(lines[end:])


def _changed_references(
    test: ExtractedTestRecord, old: ExtractedTestRecord | None, digest: str
) -> set[str]:
    left, coverage, right = _split_coverage(test)
    if old and _test_content_sha256(old.source) == digest:
        prefix, previous, suffix = _split_coverage(old)
        if left + right != prefix + suffix:
            return set()
    else:
        # A previous round may already have approved an uncommitted list.
        # Recover it only when removing appended entries reproduces its exact hash.
        for entry in _ENTRY.finditer(coverage):
            previous = coverage[:entry.start()]
            if _test_content_sha256(left + previous + right) == digest:
                break
        else:
            return set()

    before = set(_ENTRY.split(previous)[1:])
    after = set(_ENTRY.split(coverage)[1:])
    references = set()
    for entry in before ^ after:
        match = re.match(r"[^:\n]+: `([^`\n]+::[^`\n]+)`", entry)
        if not match:
            return set()
        references.add(match[1])
    return references


def _packet_source(packet: Path) -> str:
    try:
        text = packet.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""
    return text.partition("\n## Test Content\n\n```\n")[2].partition("\n```\n")[0]


def _committed_tests(path: Path, root: Path) -> dict[str, ExtractedTestRecord]:
    try:
        source = subprocess.check_output(
            ["git", "show", f"HEAD:./{path.relative_to(root).as_posix()}"],
            cwd=root, stderr=subprocess.DEVNULL, encoding="utf-8",
        )
        return {t.name: t for t in extract_tests_from_file(path, root, source=source)}
    except (OSError, subprocess.CalledProcessError, SyntaxError, UnicodeError):
        return {}


def coverage_changes(
    pending: Mapping[Path, Sequence[ExtractedTestRecord]],
    approved: Mapping[str, dict[str, str]],
    identifiers: set[str],
    root: Path,
    artifact_root: Path,
) -> dict[str, set[str]]:
    """Map previously approved tests to just the peers whose entries changed."""
    changes = {}
    for path, tests in pending.items():
        committed = None
        for test in tests:
            record = approved.get(test.identifier)
            if not record:
                continue
            digest = record["source_sha256"]
            packet = map_test_function_to_agent_md_file(path, root, artifact_root, test.name)
            source = _packet_source(packet)
            if source == test.source:
                continue  # Respect an individual review already requested with --fresh.
            if source and _test_content_sha256(source) == digest:
                old = next(iter(extract_tests_from_file(path, root, source=source)), None)
            else:
                if committed is None:
                    committed = _committed_tests(path, root)
                old = committed.get(test.name)
            peers = set()
            for reference in _changed_references(test, old, digest):
                matches = [
                    key for key in identifiers if key == reference or key.endswith("/" + reference)
                ]
                if len(matches) != 1 or matches[0] == test.identifier:
                    break
                peers.add(matches[0])
            else:
                if peers:
                    changes[test.identifier] = peers
    return changes
