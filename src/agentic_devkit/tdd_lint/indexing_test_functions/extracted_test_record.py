"""Shared record for one extracted test."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractedTestRecord:
    """One extracted test and its structured documentation."""

    # Test-file path relative to the repository root when the file is inside it.
    path: Path
    # Python function name or TypeScript test label.
    name: str
    # One-based line where the test begins, excluding any leading TypeScript JSDoc.
    line: int
    # Python syntax-tree node; None for languages that are not parsed with ast.
    node: ast.FunctionDef | ast.AsyncFunctionDef | None
    # Python docstring or cleaned TypeScript JSDoc attached to the test.
    docstring: str
    # Complete source text for this test, including its structured documentation.
    source: str = ""
    # File-level documentation shared by every extracted test.
    file_docstring: str | None = None

    @property
    def identifier(self) -> str:
        return f"{self.path.as_posix()}::{self.name}"

    @property
    def docstring_lines(self) -> range:
        """Complete lines inside the test docstring, excluding its delimiters."""
        if not self.docstring:
            return range(0)
        if self.node is not None:
            doc = self.node.body[0]
            return range(doc.lineno - self.line + 1, doc.end_lineno - self.line)
        return range(1, self.source.partition("*/")[0].count("\n"))
