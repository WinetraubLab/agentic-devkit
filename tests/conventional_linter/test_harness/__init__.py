"""Test-support harnesses for conventional-linter tests."""

from __future__ import annotations

import textwrap
from pathlib import Path

from agentic_devkit.tdd_lint.conventional_linter.run_conventional_linter import (
    run_conventional_linter,
)
from agentic_devkit.tdd_lint.indexing_test_functions.extract_tests_from_file import (
    extract_tests_from_file,
)


def _lint_source(source: str, filename: str = "test_sample.py") -> set[str]:
    """Return conventional-linter rules for one in-memory test source."""

    source = textwrap.dedent(source).strip() + "\n"
    return {
        issue.rule
        for test in extract_tests_from_file(Path(filename), Path.cwd(), source=source)
        for issue in run_conventional_linter(test)
    }
