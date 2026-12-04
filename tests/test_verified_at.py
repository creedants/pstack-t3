if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import os
import re
import subprocess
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


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "verify-landing-queue" / "SKILL.md"


def read_verified_at(text):
    match = re.search(r"- Verified at: `([0-9a-fA-F]+)`", text)
    if not match:
        raise ValueError("SKILL.md names no Verified at commit")
    return match.group(1)


def read_covered_files(text):
    match = re.search(
        r"### Covered files \(machine-readable\)\s+```text\n(.*?)```",
        text,
        re.DOTALL,
    )
    if not match:
        raise ValueError("SKILL.md names no Covered files (machine-readable) block")
    files = [line.strip() for line in match.group(1).splitlines() if line.strip()]
    if not files:
        raise ValueError("Covered files (machine-readable) block is empty")
    return files


def run_git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


def changed_since(commit, files):
    """Repository-relative covered files changed between commit and HEAD."""
    result = run_git("diff", "--name-only", f"{commit}..HEAD", "--", *files)
    if result.returncode != 0:
        raise RuntimeError(f"git diff failed: {(result.stderr or result.stdout).strip()}")
    return sorted(line.strip() for line in result.stdout.splitlines() if line.strip())


class VerifiedAtTest(unittest.TestCase):
    def test_no_covered_file_changed_since_verified_at(self):
        skill = SKILL.read_text()
        commit = read_verified_at(skill)
        files = read_covered_files(skill)
        shallow = run_git("rev-parse", "--is-shallow-repository")
        if shallow.returncode == 0 and shallow.stdout.strip() == "true":
            self.skipTest("shallow clone holds no full history to compare against")
        verify = run_git("rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
        if verify.returncode != 0:
            self.skipTest(f"commit {commit} is absent from this clone")
        changed = changed_since(commit, files)
        self.assertEqual(
            changed,
            [],
            f"covered files changed since Verified at {commit}: {', '.join(changed)}; "
            "compare each affected action with the changed code and move Verified at",
        )
