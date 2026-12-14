"""Exercise the runner and the on-disk handoff across a real process exit."""
if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import json
import os
import subprocess
import sys
import time
import unittest

from tests import test_objective as support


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


class ParallelResumeTest(support.ObjectiveCase):
    def test_partial_batch_survives_interruption(self):
        self.spec["checks"]["first"].update(parallel=True, argv=[sys.executable, "-c", """
import pathlib, sys, time
marker = pathlib.Path(sys.argv[1])
while not marker.exists():
    time.sleep(.02)
""", str(self.flag)])
        self.spec["checks"]["second"]["parallel"] = True
        self.spec["checks"]["second"]["argv"] = self.command("fast")
        self.spec["timeout"] = 30
        self.plan.write_text(json.dumps(self.spec))
        self.objective("init", self.plan)
        path = self.store / "objective.json"
        with subprocess.Popen([sys.executable, support.ROOT / "skills/pstack-run/scripts/objective.py",
                               "--store", self.store, "run", self.plan, "--jobs", "2"],
                              cwd=self.repo) as process:
            try:
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and process.poll() is None:
                    if "second" in json.loads(path.read_text())["results"]:
                        break
                    time.sleep(.02)
                self.assertEqual(json.loads(path.read_text())["active"], "first")
            finally:
                process.kill()
                process.wait()
                self.flag.touch()
        self.assertEqual(self.objective("status", "--brief")["next"], "confirm-stopped")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            result = subprocess.run([sys.executable, support.ROOT / "skills/pstack-run/scripts/objective.py",
                                     "--store", self.store, "receipt", self.plan],
                                    cwd=self.repo, capture_output=True, text=True)
            if "operation is active" not in result.stderr:
                break
            time.sleep(.02)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["checks"], {"second": "passed"})
        self.assertIn("stopped", self.objective("run", self.plan, code=2))
        done = self.objective("run", self.plan, "--confirm-stopped")
        self.assertEqual(done["remaining"], 2)
        self.assertEqual(done["pending"], [])
        self.assertEqual(self.log.read_text(), "fast last ")
