if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

from tests import check_tables_helpers as helpers

import hashlib
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock


def fence_git_environment():
    """Remove every GIT_* variable from os.environ and point GIT_CONFIG_GLOBAL and GIT_CONFIG_SYSTEM at the null device.

    A module cleanup restores os.environ to what it held at this call.
    """
    saved = dict(os.environ)

    def restore():
        os.environ.clear()
        os.environ.update(saved)

    unittest.addModuleCleanup(restore)
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        del os.environ[name]
    os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
    os.environ["GIT_CONFIG_SYSTEM"] = os.devnull


def setUpModule():
    fence_git_environment()


def tree_hashes(root):
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


class BuildGateTest(unittest.TestCase):
    def test_the_build_refuses_a_staged_synthetic_fixture_fails_when_the_build_skips_the_checkout_scan(self):
        root = helpers.copy_checkout(self.addCleanup)
        rel = "docs/__d105_synthetic_probe__.md"
        before = tree_hashes(root / "skills")
        (root / rel).write_text(
            helpers.PROBE_THREAD_LINE + "\n"
            + helpers.CATALOG_PROBE_LINE + "\n"
            + helpers.PROBE_BEARER_LINE + "\n"
        )
        helpers.git(root, "add", "--", rel)
        proc = subprocess.run(
            [sys.executable, str(root / "scripts/build.py")],
            capture_output=True, text=True, timeout=600, cwd=root,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(rel, proc.stdout + proc.stderr)
        self.assertEqual(tree_hashes(root / "skills"), before)
        status = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--", "skills"],
                                capture_output=True, text=True)
        self.assertEqual(status.stdout, "")

    def test_a_refused_build_keeps_the_skills_tree_identity_fails_when_only_bytes_are_compared(self):
        root = helpers.copy_checkout(self.addCleanup)
        skills = root / "skills"
        witness = skills / "pstack-runtime" / "SKILL.md"
        before = [(path.stat().st_dev, path.stat().st_ino) for path in (skills, witness)]
        rel = "docs/__d105_synthetic_probe__.md"
        (root / rel).write_text(
            helpers.PROBE_THREAD_LINE + "\n"
            + helpers.CATALOG_PROBE_LINE + "\n"
            + helpers.PROBE_BEARER_LINE + "\n"
        )
        helpers.git(root, "add", "--", rel)
        proc = subprocess.run(
            [sys.executable, str(root / "scripts/build.py")],
            capture_output=True, text=True, timeout=600, cwd=root,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual([(path.stat().st_dev, path.stat().st_ino) for path in (skills, witness)], before)

    def test_a_copy_holds_only_tracked_paths_fails_when_untracked_files_enter(self):
        source = helpers.make_directory(self.addCleanup)
        helpers.git(source, "init", "-q")
        helpers.write_file(source, "tracked.md", "hello")
        helpers.write_file(source, "untracked.md", "scratch")
        (source / "outside-link").symlink_to("/nonexistent-outside-target")
        helpers.git(source, "add", "tracked.md")
        helpers.git(source, "-c", "user.name=test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "init")
        root = helpers.copy_checkout(self.addCleanup, source=source)
        self.assertTrue((root / "tracked.md").is_file())
        self.assertFalse((root / "untracked.md").exists())
        self.assertFalse(os.path.lexists(root / "outside-link"))

    def test_a_copy_preserves_a_tracked_symlink_without_reading_its_target_fails_when_links_are_resolved(self):
        source = helpers.make_directory(self.addCleanup)
        helpers.git(source, "init", "-q")
        (source / "linked.md").symlink_to("/nonexistent-outside-target")
        helpers.git(source, "add", "linked.md")
        helpers.git(source, "-c", "user.name=test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "link")
        root = helpers.copy_checkout(self.addCleanup, source=source)
        self.assertTrue((root / "linked.md").is_symlink())
        self.assertEqual(os.readlink(root / "linked.md"), "/nonexistent-outside-target")

    def test_a_copy_refuses_a_tracked_path_below_a_symlinked_directory_fails_when_ancestors_are_unchecked(self):
        source = helpers.make_directory(self.addCleanup)
        helpers.git(source, "init", "-q")
        (source / "docs").mkdir()
        helpers.write_file(source, "docs/note.md", "hello")
        helpers.git(source, "add", "docs/note.md")
        helpers.git(source, "-c", "user.name=test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "init")
        outside = helpers.make_directory(self.addCleanup)
        credential = helpers.SYNTHETIC_BEARER
        helpers.write_file(outside, "note.md", credential)
        shutil.rmtree(source / "docs")
        (source / "docs").symlink_to(outside, target_is_directory=True)
        captured = []
        real_make_directory = helpers.make_directory

        def capturing(cleanup):
            root = real_make_directory(cleanup)
            captured.append(root)
            return root

        with mock.patch.object(helpers, "make_directory", side_effect=capturing):
            with self.assertRaises(ValueError) as raised:
                helpers.copy_checkout(self.addCleanup, source=source)
        self.assertIn("docs/note.md", str(raised.exception))
        self.assertTrue(captured)
        for path in captured[0].rglob("*"):
            if path.is_file() and not path.is_symlink():
                self.assertNotIn(credential, path.read_text(encoding="utf-8", errors="replace"))


if __name__ == "__main__":
    unittest.main()
