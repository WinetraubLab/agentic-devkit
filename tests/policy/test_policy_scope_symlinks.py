"""Tests in this file validate `policy scope` located at `src/agentic_devkit/policies/policy_scope.py`.
`policy scope` is responsible for validating review folders and hashing their indexed files using current working-tree content.

Symlink context: A symbolic link stores a target path rather than a copy of its target. These tests place Git-tracked symlinks inside a reviewed folder. Policy hashing follows them to target files inside the checkout, including directories outside the selected review folders. A directory target contributes the current contents of files tracked by its Git repository. Retargeting a symlink also changes the fingerprint even when target contents are identical. External targets and directory traversal cycles raise ValueError.

Shared setup: _fixture creates a Git repository with indexed source and data-type files plus configured review folders. _git runs Git in that repository. Tests supply the file changes, links, and scope configurations relevant to their scenarios.
"""

from __future__ import annotations

import unittest
from agentic_devkit.policies.policy_scope import hash_policy_scope
from tests.policy.test_harness.fixtures import _fixture, _git


class IndexedSymlinkTests(unittest.TestCase):
    def test_detects_linked_skill_changes(self) -> None:
        """Test Path: happy path

        Requirement Tested:
        `policy scope` follows a Git-tracked directory symlink in a reviewed folder and changes the review fingerprint when a tracked file in its target directory changes.
        Specialized usage: The symlink points to a shared directory outside the selected review folders but inside the same checkout, rather than storing the skill directly in the reviewed folder.

        Verification Method: verify public function output

        Verification Detail:
        Editing the target directory’s tracked skill file changes the review fingerprint while the symlink’s stored target path remains unchanged.

        Similar Coverage:
        - Happy/Failure Path Difference: `test_verify_policy_attestations.py::test_replaces_stale_data_type_digest`
          Explanation: This test detects content changes through an indexed directory link; the named test saves refreshed fingerprints after a tracked data-type file changes.
        - Scenario Difference: `test_policy_scope_symlinks.py::test_detects_nested_repository_skill_changes`
          Explanation: This test detects content changes through an indexed directory link; the named test detects changes to linked contents tracked in a nested repository.
        - Scenario Difference: `test_policy_scope_symlinks.py::test_detects_retargeted_indexed_link`
          Explanation: This test detects content changes through an indexed directory link; the named test detects retargeting an indexed directory link between identical contents.
        - Scenario Difference: `test_policy_scope.py::test_hashes_configured_folders_only`
          Explanation: This test detects content changes through an indexed directory link; the named test excludes changes outside configured review folders.
        - Scenario Difference: `test_policy_scope.py::test_hashes_newly_added_root`
          Explanation: This test detects content changes through an indexed directory link; the named test includes contents after their folder becomes a review root.
        - Scenario Difference: `test_policy_scope.py::test_hashes_only_git_index_files`
          Explanation: This test detects content changes through an indexed directory link; the named test ignores new files until Git stages them.
        - Scenario Difference: `test_policy_scope.py::test_hashes_symlinked_scope_folders`
          Explanation: This test detects content changes through an indexed directory link; the named test tracks content changes through a linked review root.
        - Scenario Difference: `test_policy_scope.py::test_detects_retargeted_scope_link`
          Explanation: This test detects content changes through an indexed directory link; the named test detects retargeting a configured review root between empty folders.
        """
        root = _fixture(self)
        folder = root / 'shared'
        folder.mkdir()
        (folder / 'SKILL.md').write_text('Original skill')
        (root / 'src/skill').symlink_to('../shared', target_is_directory=True)
        _git(root, 'add', 'shared', 'src/skill')
        before = hash_policy_scope(root)
        (folder / 'SKILL.md').write_text('Changed skill')
        self.assertNotEqual(before, hash_policy_scope(root))

    def test_detects_retargeted_indexed_link(self) -> None:
        """Test Path: happy path

        Requirement Tested:
        `policy scope` changes the review fingerprint when a Git-tracked directory symlink in a reviewed folder is retargeted between directories inside the checkout, even if both targets contain identical tracked files.
        Specialized usage: The symlink points to a different directory within the checkout rather than retaining its original target; both directories contain the same skill text.

        Verification Method: verify public function output

        Verification Detail:
        Replacing the symlink’s stored target path changes the review fingerprint despite identical tracked file contents at the two targets.

        Similar Coverage:
        - Scenario Difference: `test_policy_scope_symlinks.py::test_detects_linked_skill_changes`
          Explanation: This test detects retargeting an indexed directory link between identical contents; the named test detects content changes through an indexed directory link.
        - Scenario Difference: `test_policy_scope_symlinks.py::test_detects_nested_repository_skill_changes`
          Explanation: This test detects retargeting an indexed directory link between identical contents; the named test detects changes to linked contents tracked in a nested repository.
        - Scenario Difference: `test_policy_scope.py::test_detects_retargeted_scope_link`
          Explanation: This test detects retargeting an indexed directory link between identical contents; the named test detects retargeting of a configured review root between empty folders.
        - Scenario Difference: `test_policy_scope.py::test_hashes_symlinked_scope_folders`
          Explanation: This test detects retargeting an indexed directory link between identical contents; the named test tracks content changes through a linked review root.
        - Scenario Difference: `test_policy_scope.py::test_hashes_only_git_index_files`
          Explanation: This test detects retargeting a tracked directory symlink despite identical target contents; the named test ignores files until they enter the Git index.
        - Scenario Difference: `test_policy_scope.py::test_hashes_newly_added_root`
          Explanation: This test detects retargeting a tracked directory symlink despite identical target contents; the named test includes file contents after their directory becomes a review root.
        - Scenario Difference: `test_policy_scope.py::test_hashes_configured_folders_only`
          Explanation: This test detects retargeting a tracked directory symlink despite identical target contents; the named test excludes file changes outside the selected review folders.
        - Happy/Failure Path Difference: `test_verify_policy_attestations.py::test_replaces_stale_data_type_digest`
          Explanation: This test detects retargeting a tracked directory symlink despite identical target contents; the named test saves refreshed fingerprints during verification after a tracked data-type file changes.
        """
        root = _fixture(self)
        for name in ('one', 'two'):
            folder = root / 'shared' / name
            folder.mkdir(parents=True)
            (folder / 'SKILL.md').write_text('Original skill')
        link = root / 'src/skill'
        link.symlink_to('../shared/one', target_is_directory=True)
        _git(root, 'add', 'shared', 'src/skill')
        before = hash_policy_scope(root)
        link.unlink()
        link.symlink_to('../shared/two', target_is_directory=True)
        self.assertNotEqual(before, hash_policy_scope(root))

    def test_detects_nested_repository_skill_changes(self) -> None:
        """Test Path: happy path

        Requirement Tested:
        `policy scope` follows a Git-tracked directory symlink into a nested repository and changes the review fingerprint when a file tracked by that target repository changes.
        Specialized usage: The symlink belongs to the enclosing repository, but its target directory is a nested repository whose own Git index tracks the skill file.

        Verification Method: verify public function output

        Verification Detail:
        Editing the skill file tracked only by the nested repository changes the enclosing repository’s review fingerprint without retargeting the symlink.

        Similar Coverage:
        - Happy/Failure Path Difference: `test_verify_policy_attestations.py::test_replaces_stale_data_type_digest`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test saves refreshed fingerprints after a tracked data-type file changes.
        - Scenario Difference: `test_policy_scope_symlinks.py::test_detects_linked_skill_changes`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test detects content changes through an indexed directory link.
        - Scenario Difference: `test_policy_scope_symlinks.py::test_detects_retargeted_indexed_link`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test detects retargeting an indexed directory link between identical contents.
        - Scenario Difference: `test_policy_scope.py::test_hashes_configured_folders_only`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test excludes changes outside configured review folders.
        - Scenario Difference: `test_policy_scope.py::test_hashes_newly_added_root`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test includes contents after their folder becomes a review root.
        - Scenario Difference: `test_policy_scope.py::test_hashes_only_git_index_files`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test ignores new files until Git stages them.
        - Scenario Difference: `test_policy_scope.py::test_hashes_symlinked_scope_folders`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test tracks content changes through a linked review root.
        - Scenario Difference: `test_policy_scope.py::test_detects_retargeted_scope_link`
          Explanation: This test detects changes to linked contents tracked in a nested repository; the named test detects retargeting a configured review root between empty folders.
        """
        root = _fixture(self)
        shared = root / 'vendor'
        shared.mkdir()
        _git(shared, 'init', '-q')
        (shared / 'SKILL.md').write_text('Original')
        _git(shared, 'add', 'SKILL.md')
        (root / 'src/skill').symlink_to('../vendor', target_is_directory=True)
        _git(root, 'add', 'src/skill')
        before = hash_policy_scope(root)
        (shared / 'SKILL.md').write_text('Changed')
        self.assertNotEqual(before, hash_policy_scope(root))


    def test_rejects_external_links(self) -> None:
        """Test Path: failure path

        Requirement Tested:
        `policy scope` rejects a Git-tracked symlink in a reviewed folder when its resolved target lies outside the enclosing checkout.
        A directory symlink points to the checkout’s parent rather than a directory inside the checkout, so hashing rejects the external target.

        Verification Method: verify public function output

        Verification Detail:
        The public hash function raises ValueError when the reviewed symlink points to the checkout’s parent directory.

        Similar Coverage:
        - Scenario Difference: `test_policy_scope_symlinks.py::test_rejects_circular_links`
          Explanation: This test rejects an indexed link outside the repository; the named test rejects an indexed link creating a directory traversal cycle.
        - Scenario Difference: `test_policy_scope.py::test_rejects_invalid_scope_configuration`
          Explanation: This test rejects an indexed link outside the repository; the named test rejects invalid review-root configuration.
        """
        root = _fixture(self)
        link = root / 'src/link'
        link.symlink_to(root.parent, target_is_directory=True)
        _git(root, 'add', 'src/link')
        # Input check
        with self.assertRaises(ValueError):
            hash_policy_scope(root)

    def test_rejects_circular_links(self) -> None:
        """Test Path: failure path

        Requirement Tested:
        `policy scope` rejects a Git-tracked directory symlink when following its target would revisit a directory already being traversed.
        A symlink points to its own containing directory, so following that directory’s tracked entries encounters the same symlink again and causes rejection.

        Verification Method: verify public function output

        Verification Detail:
        The public hash function raises ValueError when the reviewed symlink points back to its containing directory.

        Similar Coverage:
        - Scenario Difference: `test_policy_scope_symlinks.py::test_rejects_external_links`
          Explanation: This test rejects an indexed link creating a directory traversal cycle; the named test rejects an indexed link outside the repository.
        - Scenario Difference: `test_policy_scope.py::test_rejects_invalid_scope_configuration`
          Explanation: This test rejects an indexed link creating a directory traversal cycle; the named test rejects invalid review-root configuration.
        """
        root = _fixture(self)
        link = root / 'src/link'
        link.symlink_to('.', target_is_directory=True)
        _git(root, 'add', 'src/link')
        # Input check
        with self.assertRaises(ValueError):
            hash_policy_scope(root)


if __name__ == "__main__":
    unittest.main()
