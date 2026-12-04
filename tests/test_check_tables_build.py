from tests import check_tables_helpers as helpers

import hashlib
import os
import subprocess
import sys
import unittest
from pathlib import Path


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


if __name__ == "__main__":
    unittest.main()
