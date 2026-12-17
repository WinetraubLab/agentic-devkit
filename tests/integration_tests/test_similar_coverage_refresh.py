"""Tests in this file validate `review workflow` located at `src/agentic_devkit/tdd_lint/cli/run_lint_pipeline.py`.
`review workflow` is responsible for selecting reviews and recording passing proof.

_new_repository creates three tests. The Python test_positive and TypeScript
negative tests both verify absolute values. The Python assertion uses == 1.
Both requirements say "calculates". The third test stays unchanged.
Each file contains a module declaration, a blank line and one test.

_approve generates packets, simulates passing reviews and runs lint to save
the manifest. _add_coverage inserts reciprocal Scenario Difference entries
for the two supplied peers. Each explanation contrasts their operand signs.
_git and _commit run Git in the temporary repository.
"""

import hashlib
import tempfile
import unittest
from pathlib import Path

from agentic_devkit.tdd_lint.cli.run_lint_pipeline import (
    create_agent_md_files,
    run_lint_pipeline,
)
from tests.integration_tests.test_harness.usage_scenarios import (
    complete_packets,
    manifest_records,
    packet_paths,
    write_source,
)
from tests.policy.test_harness.fixtures import _commit, _git


class SimilarCoverageRefreshTests(unittest.TestCase):
    def _new_repository(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.python = self.root / "tests/test_numbers.py"
        self.typescript = self.root / "tests/numbers.test.ts"
        declaration = (
            "Tests in this file validate `numbers` located at `src`.\n"
            "`numbers` is responsible for calculating absolute values."
        )
        (self.root / "src").mkdir()
        py_test = '''def test_positive():
    """Test Path: happy path

    Requirement Tested:
    `numbers` calculates absolute values.
    Standard usage: The scenario demonstrates baseline behavior.

    Verification Method: verify public function output
    """
    assert abs(1) == 1'''
        ts_test = '''/**
 * Test Path: happy path
 *
 * Requirement Tested:
 * `numbers` calculates absolute values.
 * Specialized usage: The operand is negative instead of positive.
 *
 * Verification Method: verify public function output
 */
test("negative", () => assert.equal(Math.abs(-1), 1));'''
        write_source(self.python, f'"""{declaration}"""\n\n{py_test}\n')
        write_source(self.typescript, f'/**{declaration}*/\n\n{ts_test}\n')
        other = self.python.read_text().replace("test_positive", "test_other")
        write_source(self.root / "tests/test_other.py", other)

    def _approve(self) -> None:
        creation = create_agent_md_files(repo_root=self.root)
        self.assertFalse(creation.issues)
        self.assertEqual(4, len(creation.generated_artifacts))
        complete_packets(self.root, status="pass", evidence="Original tests reviewed")
        self.assertFalse(run_lint_pipeline(repo_root=self.root).issues)

    def _add_coverage(self, positive: str, negative: str) -> None:
        for path, prefix, closing, peer, difference in (
            (self.python, "    ", '    """', negative, "positive instead of negative"),
            (self.typescript, " * ", " */", positive, "negative instead of positive"),
        ):
            entry = (
                f"{prefix.rstrip()}\n{prefix}Similar Coverage:\n"
                f"{prefix}- Scenario Difference: `{peer}`\n"
                f"{prefix}  Explanation: The operand is {difference}.\n"
            )
            path.write_text(path.read_text().replace(closing + "\n", entry + closing + "\n"))

    def test_coverage_edits_preserve_approval(self) -> None:
        """Test Path: happy path

        Requirement Tested:
        `review workflow` preserves individual approvals when only coverage explanations change, unless reviewers request fresh reviews.
        Specialized usage: A reviewer flags overlapping tests, so each now explains how its scenario differs.

        Verification Method: verify public function output

        Verification Detail:
        The harness simulates passing individual reviews. Only the overlapping pair requires review.
        Pending review blocks lint. The manifest stays unchanged until pair approval renews both full source hashes.
        The next run leaves no packets. After cleanup, editing the committed explanations reopens only the pair.
        A fresh request regenerates all three individual packets and the relationship packet.

        Similar Coverage:
        - Happy/Failure Path Difference: `test_similar_coverage_refresh.py::test_behavioral_edits_require_review`
          Explanation: Here both tests only explain the overlap. The other test changes behavior or lacks the approved source for comparison.
        - Happy/Failure Path Difference: `test_pre_commit_review_workflow.py::test_stale_test_requires_review`
          Explanation: Explanations reopen one pair here. A revised requirement reopens one test and all its pairs there.
        - Scenario Difference: `test_pre_commit_review_workflow.py::test_refresh_scenario`
          Explanation: Here a fresh request overrides pair-only review. The other test replaces all existing packets.
        - Scenario Difference: `test_pre_commit_review_workflow.py::test_nominal_review_scenario`
          Explanation: Pair approval renews existing hashes here. An individual scorecard establishes initial approval there.
        - Happy/Failure Path Difference: `test_pre_commit_review_workflow.py::test_incomplete_review_preserves_manifest`
          Explanation: A pending pair delays renewal here. A pending individual scorecard delays replacement there.
        - Happy/Failure Path Difference: `test_build_manifest_from_agent_md_files.py::test_pending_review_is_not_recorded`
          Explanation: Here an approved pair renews existing proof. The other test withholds initial proof for an unfinished scorecard.
        - Happy/Failure Path Difference: `test_build_manifest_from_agent_md_files.py::test_added_function_preserves_existing_proof`
          Explanation: Here only coverage explanations change. The other test keeps approval for unchanged source when a new test appears in the same file.
        - Happy/Failure Path Difference: `test_build_manifest_from_agent_md_files.py::test_deleted_function_proof_removed`
          Explanation: Here only coverage explanations change. The other test keeps approval for unchanged source when a neighboring test is removed.
        - Scenario Difference: `test_build_manifest_from_agent_md_files.py::test_manifest_accepts_old_review_contract`
          Explanation: Here only coverage explanations change. The other test keeps approval for unchanged source when the review contract changes.
        - Scenario Difference: `test_build_manifest_from_agent_md_files.py::test_recording_keeps_current_proof`
          Explanation: Here only coverage explanations change. The other test keeps approval for unchanged source when the source still matches its approved hash.
        """
        self._new_repository()
        self._approve()
        before = manifest_records(self.root)
        self._add_coverage("test_numbers.py::test_positive", "numbers.test.ts::negative")

        cross = self.root / "tests/agentic_review_artifacts/cross_test_review.agent.md"
        creation = create_agent_md_files(repo_root=self.root)
        self.assertEqual((cross,), creation.generated_artifacts)
        packet = cross.read_text()
        self.assertEqual(1, packet.count("| pending | pending |"))
        self.assertIn("::negative` | `tests/test_numbers.py::test_positive` | pending", packet)
        self.assertTrue(run_lint_pipeline(repo_root=self.root).issues)
        self.assertEqual(before, manifest_records(self.root))

        cross.write_text(packet.replace(
            "| pending | pending | Replace with classification evidence. |",
            "| yes | Scenario Difference | The operands have opposite signs. |",
        ))
        result = run_lint_pipeline(repo_root=self.root)
        self.assertFalse(result.issues)
        self.assertEqual(2, result.recorded_count)
        records = {row["test"]: row for row in manifest_records(self.root)}
        for path, name in ((self.python, "test_positive"), (self.typescript, "negative")):
            source = path.read_text().split("\n\n", 1)[1].rstrip()
            self.assertEqual(hashlib.sha256(source.encode()).hexdigest(), records[name]["source_sha256"])
        self.assertFalse(create_agent_md_files(repo_root=self.root).generated_artifacts)
        self.assertEqual([], packet_paths(self.root))

        with self.subTest("clarify the explanations after committing the approved tests"):
            _git(self.root, "init", "-q")
            _commit(self.root)
            for path in (self.python, self.typescript):
                text = path.read_text().replace("Explanation: The operand", "Explanation: This operand")
                path.write_text(text)
            creation = create_agent_md_files(repo_root=self.root)
            self.assertEqual((cross,), creation.generated_artifacts)

        with self.subTest("explicit fresh review overrides existing approvals"):
            fresh = create_agent_md_files(repo_root=self.root, force_fresh=True)
            self.assertCountEqual(
                [
                    cross.name, "test_other__test_other.agent.md",
                    "test_numbers__test_positive.agent.md", "numbers.test__negative.agent.md",
                ],
                [path.name for path in fresh.generated_artifacts],
            )

    def test_behavioral_edits_require_review(self) -> None:
        """Test Path: failure path

        Requirement Tested:
        `review workflow` requires individual reviews for behavioral edits or unverifiable coverage changes.
        When one test changes an assertion and another revises its requirement alongside coverage explanations, both require review.

        Verification Method: verify public function output

        Verification Detail:
        The harness simulates passing reviews. A second case removes the packets while Git holds older sources.
        Both cases reopen the two edited tests and their relationship review.
        The unchanged test keeps its approval. Lint rejects pending reviews and preserves the original records.

        Similar Coverage:
        - Happy/Failure Path Difference: `test_similar_coverage_refresh.py::test_coverage_edits_preserve_approval`
          Explanation: Here behavioral edits or missing sources reopen individual reviews. The other test adds only explanations and reopens one pair.
        - Scenario Difference: `test_pre_commit_review_workflow.py::test_stale_test_requires_review`
          Explanation: Here two tests gain coverage entries alongside other edits. The other test changes one requirement without adding coverage entries.
        """
        for reason in ("behavior changed", "approved source unavailable"):
            with self.subTest(reason=reason):
                self._new_repository()
                if reason == "approved source unavailable":
                    _git(self.root, "init", "-q")
                    _commit(self.root)
                    for path in (self.python, self.typescript):
                        path.write_text(path.read_text().replace("calculates", "returns"))

                self._approve()
                before = manifest_records(self.root)
                if reason == "approved source unavailable":
                    create_agent_md_files(repo_root=self.root)
                    # Input check
                    self.assertEqual([], packet_paths(self.root))

                self._add_coverage("test_numbers.py::test_positive", "numbers.test.ts::negative")
                if reason == "behavior changed":
                    self.python.write_text(self.python.read_text().replace("== 1", "== 2"))
                    self.typescript.write_text(self.typescript.read_text().replace("calculates", "returns"))

                creation = create_agent_md_files(repo_root=self.root)
                self.assertCountEqual(
                    [
                        "test_numbers__test_positive.agent.md", "numbers.test__negative.agent.md",
                        "cross_test_review.agent.md",
                    ],
                    [path.name for path in creation.generated_artifacts],
                )
                self.assertTrue(run_lint_pipeline(repo_root=self.root).issues)
                self.assertEqual(before, manifest_records(self.root))
