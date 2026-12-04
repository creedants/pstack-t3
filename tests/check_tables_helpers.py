if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import sys
import tempfile
import unittest
from pathlib import Path

import tests.check_tests.support as _support

sys.path.insert(0, str(Path(_support.__file__).resolve().parents[2] / "scripts"))

import os
import shutil
import subprocess

from _check import tables as tables_mod
from _check.vocabulary import FORBIDDEN, RETIRED_TOOLS
from tests.check_tests.support import ROOT, check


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


WAIVER_STEMS = ("feature", "bug-fix", "refactoring", "perf-issue", "hillclimb", "authoring-a-skill")
DISPLAY = {"feature": "Feature", "bug-fix": "Bug fix", "refactoring": "Refactoring",
           "perf-issue": "Perf issue", "hillclimb": "Hillclimb", "authoring-a-skill": "Authoring a skill"}


def synthetic_waivers():
    return {(stem, attempt): (("Arena",) if attempt == "first" else ("How", "Arena"))
            for stem in WAIVER_STEMS for attempt in ("first", "fix", "bounce")}


def waiver_text(rows):
    return "\n".join(["# Rules", "", "| Playbook | `first` | `fix` and `bounce` |",
                      "| --- | --- | --- |"] + rows) + "\n"


def waiver_row(stem, first="Arena", retry="How, Arena"):
    return f"| {DISPLAY[stem]} | {first} | {retry} |"



SYNTHETIC_THREAD_ID = "mcp:" + "11111111-2222-3333-4444-555555555555"
SYNTHETIC_THREAD_ID_UPPER = "MCP:" + "11111111-2222-3333-4444-555555555555"
SYNTHETIC_LAUNCH_ID = "mcp:launch:" + "ab12" * 16
SYNTHETIC_LAUNCH_ID_UPPER = "MCP:LAUNCH:" + "AB12" * 16
SYNTHETIC_BEARER = "Authorization: Bearer " + "synthetic-token-0123456789abcdef"
SYNTHETIC_BEARER_LOWER = "authorization: bearer " + "synthetic-token-0123456789abcdef"
SYNTHETIC_GHP = "token ghp_" + "synthetic0123456789abcdef01234567 here"
SYNTHETIC_SK = "key sk-" + "synthetic0123456789abcdef here"
SYNTHETIC_GHP_EXAMPLE = "token ghp_" + "example0123456789abcdef here"
CATALOG_LINES = ('{"parentThreadId": "fixture",', ' "providers": []}')
CATALOG_KEY_THEN_COLON_LINES = ('{"parentThreadId": "fixture",', ' "providers"', ': []}')
CATALOG_SEPARATE_OBJECTS_LINES = ('[{"parentThreadId": "fixture"},', ' {"providers": []}]')
CATALOG_NESTED_OBJECT_LINES = ('{"parentThreadId": "fixture",', ' "inner": {"providers": 1},', ' "providers": []}')
CATALOG_NESTED_ONLY_LINE = '{"parentThreadId": "fixture", "inner": {"providers": []}}'
CATALOG_PROBE_LINE = '{"parentThreadId": "synthetic-probe", "providers"' + ": []}"
PROBE_THREAD_LINE = "probe " + "mcp:" + "22222222-3333-4444-5555-666666666666"
PROBE_BEARER_LINE = "Authorization: Bearer " + "synthetic-probe-token-0123456789abcdef"


def vocabulary_text(rows):
    return "\n".join(["# Vocabulary", "", "| pstack says | In T3 |",
                      "| --- | --- |", "| pstack | tool one with action |"] + rows) + "\n"


def make_directory(cleanup):
    temporary = tempfile.TemporaryDirectory()
    cleanup(temporary.cleanup)
    return Path(temporary.name)


def write_file(root, name, *lines):
    path = root / name
    path.write_text("\n".join(lines) + "\n")
    return path


def git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def git_checkout(cleanup):
    root = make_directory(cleanup)
    git(root, "init", "-q")
    write_file(root, "tracked.md", "hello")
    git(root, "add", "tracked.md")
    git(root, "-c", "user.name=test", "-c", "user.email=test@example.com",
        "commit", "-qm", "init")
    return root


def full_checkout(cleanup):
    root = make_directory(cleanup)
    for rel in tables_mod.SOURCE_CHECKOUT_MARKERS:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# marker\n")
    (root / "docs").mkdir()
    return root


def vocabulary_checkout(cleanup):
    """A source checkout holding the real vocabulary document."""
    root = full_checkout(cleanup)
    target = root / tables_mod.VOCABULARY_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text((ROOT / tables_mod.VOCABULARY_REL).read_text(encoding="utf-8"))
    return root


def copy_checkout(cleanup, source=ROOT):
    """A temporary git checkout holding the working bytes of every tracked file in source.

    Only tracked paths enter the copy, so an untracked file or symlink never
    does. Every ancestor component of each tracked path under the source is
    checked with os.path.islink before that path is read or copied; a symlinked
    ancestor refuses the path with a ValueError naming the tracked path, so its
    external bytes never enter the copy. A tracked path that is itself a symlink
    is recreated with the same target; that target is never read.
    """
    root = make_directory(cleanup)
    listing = subprocess.run(
        ["git", "-C", str(source), "ls-files", "-z", "--cached"],
        capture_output=True, check=True,
    )
    source = Path(source)
    for entry in listing.stdout.split(b"\0"):
        if not entry:
            continue
        rel = entry.decode("utf-8", "surrogateescape")
        parts = Path(rel).parts
        for depth in range(1, len(parts)):
            ancestor = source.joinpath(*parts[:depth])
            if os.path.islink(ancestor):
                raise ValueError(f"copy_checkout refuses tracked path {rel!r}: "
                                 f"ancestor {ancestor.relative_to(source).as_posix()!r} is a symlink")
        origin = source / rel
        target = root / rel
        if origin.is_symlink():
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.is_symlink():
                target.symlink_to(os.readlink(origin))
        elif origin.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, target)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-qm", "copy")
    return root
