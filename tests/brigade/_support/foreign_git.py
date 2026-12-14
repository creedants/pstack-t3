"""A git wrapper that answers in a foreign locale unless the caller asks for C.

install writes the wrapper into a directory and returns the directory, the log path, and a sentinel. The
wrapper forwards every call to the real git with the same exit status. Under a locale that gettext would
choose, it replaces the English repository and remote diagnostics the product classifies on. A test
prepends the directory to PATH and passes the log and sentinel through the environment.
"""
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

WRAPPER = '''#!/usr/bin/env python3
import json
import os
import subprocess
import sys

REAL = __REAL__
LOCALIZED = (
    ("fatal: not a git repository (or any parent up to mount point /)",
     "fatal: pas un d\\u00e9p\\u00f4t git (ni aucun parent jusqu'au point de montage /)"),
    ("fatal: not a git repository (or any of the parent directories)",
     "fatal: pas un d\\u00e9p\\u00f4t git (ni aucun des r\\u00e9pertoires parents)"),
    ("error: No such remote 'origin'", "erreur : aucun distant nomm\\u00e9 \\u00ab origin \\u00bb"),
)


def locale_name():
    """The value gettext uses, with an empty variable read as unset."""
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(name)
        if value:
            return value
    return ""


def main():
    argv = sys.argv[1:]
    log = os.environ.get("BRIGADE_FOREIGN_GIT_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"argv": argv,
                                     "lc_all": os.environ.get("LC_ALL"),
                                     "long_message": os.environ.get("LANG"),
                                     "sentinel": os.environ.get("BRIGADE_FOREIGN_GIT_SENTINEL")}) + "\\n")
    # The repository probe compact uses is rev-parse, and onboard reads the trunk with symbolic-ref.
    if os.environ.get("BRIGADE_FOREIGN_GIT_FAIL") == "rev-parse" and (
            "rev-parse" in argv or "symbolic-ref" in argv):
        sys.stderr.write("fatal: unrelated wrapper failure\\n")
        return 128
    proc = subprocess.run([REAL, *argv], capture_output=True)
    out, err = proc.stdout, proc.stderr
    if locale_name() not in ("", "C", "POSIX"):
        for english, french in LOCALIZED:
            out = out.replace(english.encode("utf-8"), french.encode("utf-8"))
            err = err.replace(english.encode("utf-8"), french.encode("utf-8"))
    sys.stdout.buffer.write(out)
    sys.stderr.buffer.write(err)
    return proc.returncode


raise SystemExit(main())
'''


@dataclass(frozen=True)
class ForeignGit:
    """The directory that holds the wrapper, its call log, and the sentinel it records."""

    directory: Path
    log: Path
    sentinel: str

    def environment(self, base):
        """The base environment with the wrapper first on PATH and this wrapper's log and sentinel set."""
        env = dict(base)
        env["PATH"] = str(self.directory) + os.pathsep + env.get("PATH", "")
        env["BRIGADE_FOREIGN_GIT_LOG"] = str(self.log)
        env["BRIGADE_FOREIGN_GIT_SENTINEL"] = self.sentinel
        return env


def install(directory, sentinel=None):
    """Write the wrapper into directory and return what a test needs to run it first on PATH."""
    real = shutil.which("git")
    if real is None:
        raise RuntimeError("git is not on PATH")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    log = directory / "calls.jsonl"
    sentinel = sentinel or f"foreign-git-{os.getpid()}-{time.time_ns()}"
    script = directory / "git"
    script.write_text(WRAPPER.replace("__REAL__", repr(real)), encoding="utf-8")
    script.chmod(0o755)
    return ForeignGit(directory, log, sentinel)
