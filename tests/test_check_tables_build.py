import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.check_tests.support import ROOT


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


class BuildGateTest(unittest.TestCase):
    @staticmethod
    def _remove_probe(rel):
        subprocess.run(["git", "-C", str(ROOT), "reset", "-q", "HEAD", "--", rel], capture_output=True)
        subprocess.run(["rm", "-f", str(ROOT / rel)], capture_output=True)

    def test_the_build_refuses_a_staged_synthetic_fixture_fails_when_the_build_skips_the_checkout_scan(self):
        rel = "docs/__d105_synthetic_probe__.md"
        self.addCleanup(self._remove_probe, rel)
        (ROOT / rel).write_text(
            "probe mcp:22222222-3333-4444-5555-666666666666\n"
            '{"parentThreadId": "synthetic-probe", "providers": []}\n'
            "Authorization: Bearer synthetic-probe-token-0123456789abcdef\n"
        )
        staged = subprocess.run(["git", "-C", str(ROOT), "add", "--", rel],
                                capture_output=True, text=True)
        self.assertEqual(staged.returncode, 0, staged.stderr)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "out"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts/build.py"), "--out", str(out)],
                capture_output=True, text=True, timeout=600,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(rel, proc.stdout + proc.stderr)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
