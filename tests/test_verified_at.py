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


def read_verified_blobs(text):
    match = re.search(
        r"### Verified blobs \(machine-readable\)\s+```text\n(.*?)```",
        text,
        re.DOTALL,
    )
    if not match:
        raise ValueError("SKILL.md names no Verified blobs (machine-readable) block")
    blobs = {}
    for line in match.group(1).splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"bad Verified blobs line: {line!r}")
        blob, path = parts
        if not re.fullmatch(r"[0-9a-f]{40}", blob):
            raise ValueError(f"bad Verified blobs line: {line!r}")
        if path in blobs:
            raise ValueError(f"duplicate Verified blobs path: {path!r}")
        blobs[path] = blob
    if not blobs:
        raise ValueError("Verified blobs (machine-readable) block is empty")
    return blobs


def check_blobs_match_covered(files, blobs):
    missing = [path for path in files if path not in blobs]
    extra = [path for path in blobs if path not in files]
    if missing or extra:
        raise AssertionError(
            f"Verified blobs disagree with Covered files: missing {missing}, extra {extra}; "
            "record one blob id per covered path"
        )


def run_git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


class VerifiedAtTest(unittest.TestCase):
    def test_no_covered_file_changed_since_verified_at(self):
        skill = SKILL.read_text()
        commit = read_verified_at(skill)
        files = read_covered_files(skill)
        blobs = read_verified_blobs(skill)
        check_blobs_match_covered(files, blobs)
        changed = []
        for path in files:
            expected = blobs.get(path)
            result = run_git("rev-parse", f"HEAD:{path}")
            actual = result.stdout.strip() if result.returncode == 0 else None
            if expected is None or actual != expected:
                changed.append(path)
        self.assertEqual(
            changed,
            [],
            f"covered files changed since Verified at {commit}: {', '.join(changed)}; "
            "run git diff --stat <Verified at>..HEAD -- t3/added/landing/scripts/land.py "
            "t3/added/landing/scripts/landing_lib/ "
            "when the verified commit is available. Otherwise compare recorded blob ids with "
            "git rev-parse HEAD:<path> for each covered path. Read changed paths still in HEAD with "
            "git diff <recorded-blob-id> HEAD:<path>. Treat a covered path absent from HEAD as a deletion. "
            "Deepen a shallow checkout to retrieve missing old blobs. "
            "Compare each affected action with the changed code and run the checker. "
            "Then move Verified at and record fresh ids with "
            "git rev-parse <commit>:<path> for each covered path",
        )


def synthetic_skill_text(covered, rows):
    return (
        "### Covered files (machine-readable)\n```text\n"
        + "".join(f"{path}\n" for path in covered)
        + "```\n"
        + "### Verified blobs (machine-readable)\n```text\n"
        + "".join(f"{row}\n" for row in rows)
        + "```\n"
    )


class VerifiedBlobsAgreementTest(unittest.TestCase):
    def test_extra_blob_path_fails_exact_agreement(self):
        covered = [
            "t3/added/landing/scripts/landing_lib/seam.py",
            "t3/added/landing/scripts/landing_lib/drain.py",
        ]
        rows = [
            f"{'0' * 40} t3/added/landing/scripts/landing_lib/seam.py",
            f"{'1' * 40} t3/added/landing/scripts/landing_lib/drain.py",
            f"{'2' * 40} t3/added/landing/scripts/landing_lib/extra.py",
        ]
        files = read_covered_files(synthetic_skill_text(covered, rows))
        blobs = read_verified_blobs(synthetic_skill_text(covered, rows))
        with self.assertRaises(AssertionError) as ctx:
            check_blobs_match_covered(files, blobs)
        self.assertIn("t3/added/landing/scripts/landing_lib/extra.py", str(ctx.exception))

    def test_malformed_duplicate_row_before_valid_row_fails(self):
        covered = ["t3/added/landing/scripts/landing_lib/seam.py"]
        rows = [
            "ZZZ t3/added/landing/scripts/landing_lib/seam.py",
            f"{'0' * 40} t3/added/landing/scripts/landing_lib/seam.py",
        ]
        with self.assertRaises(ValueError) as ctx:
            read_verified_blobs(synthetic_skill_text(covered, rows))
        self.assertIn("ZZZ", str(ctx.exception))
        self.assertIn("t3/added/landing/scripts/landing_lib/seam.py", str(ctx.exception))

    def test_missing_covered_path_fails_exact_agreement(self):
        covered = [
            "t3/added/landing/scripts/landing_lib/seam.py",
            "t3/added/landing/scripts/landing_lib/drain.py",
        ]
        rows = [
            f"{'0' * 40} t3/added/landing/scripts/landing_lib/seam.py",
        ]
        files = read_covered_files(synthetic_skill_text(covered, rows))
        blobs = read_verified_blobs(synthetic_skill_text(covered, rows))
        with self.assertRaises(AssertionError) as ctx:
            check_blobs_match_covered(files, blobs)
        self.assertIn("t3/added/landing/scripts/landing_lib/drain.py", str(ctx.exception))
