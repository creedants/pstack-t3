"""A git first on PATH that answers in French unless its caller set LC_ALL=C.

It runs the real git with LC_ALL=C and passes stdin, stdout and the exit status through. Unless the caller's own
LC_ALL is C, it rewrites the two diagnostics brigade reads into the text git's French catalog prints for them. No
installed locale is needed, so Linux sees the same French as a Mac whose git answers in French. It sets
GIT_DISCOVERY_ACROSS_FILESYSTEM, because git words the first diagnostic differently when /tmp is its own mount.
"""
import os
import shutil
import sys
from pathlib import Path
from unittest import mock

NOT_A_REPOSITORY = "fatal : ni ceci ni aucun de ses répertoires parents n'est un dépôt git : .git"

STUB = """#!{python}
import os, re, subprocess, sys
done = subprocess.run([{git!r}, *sys.argv[1:]], stderr=subprocess.PIPE,
                      env={{**os.environ, "LC_ALL": "C", "GIT_DISCOVERY_ACROSS_FILESYSTEM": "1"}})
err = done.stderr
if os.environ.get("LC_ALL") != "C":
    err = re.sub(rb"^fatal: not a git repository \\(or any of the parent directories\\): (.*)$",
                 "fatal : ni ceci ni aucun de ses répertoires parents n'est un dépôt git : \\\\1".encode(), err, flags=re.M)
    err = re.sub(rb"^error: No such remote '(.*)'$", "erreur : Pas de serveur distant '\\\\1'".encode(), err, flags=re.M)
sys.stderr.buffer.write(err)
sys.exit(done.returncode)
"""


def use_french_git(case):
    """Put the French git first on PATH and drop LC_ALL, as in a shell on a Mac whose git answers in French."""
    real = shutil.which("git")
    bindir = Path(case.temporary.name) / "french-git"
    bindir.mkdir()
    script = bindir / "git"
    script.write_text(STUB.format(python=sys.executable, git=real), encoding="utf-8")
    script.chmod(0o755)
    patcher = mock.patch.dict(os.environ, {"PATH": os.pathsep.join([str(bindir), os.environ.get("PATH", "")])})
    patcher.start()
    case.addCleanup(patcher.stop)
    os.environ.pop("LC_ALL", None)
