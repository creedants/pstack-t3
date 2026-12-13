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
import unittest
import subprocess
import sys

from tests.test_adaptive_execution import ROOT, PlannerCase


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


class ObjectiveTest(PlannerCase):
    def setUp(self):
        super().setUp()
        self.project()
        self.store = self.repo.parent / "state"
        self.plan = self.repo.parent / "plan.json"
        self.log = self.repo.parent / "log"
        self.flag = self.repo.parent / "fail"
        self.spec = dict(goal="verify fixture", timeout=5, attempts=6, checks={
            "last": dict(after=["first", "second"], argv=self.command("last")),
            "first": dict(argv=self.command("first")),
            "second": dict(argv=self.command("second")),
        })
        self.plan.write_text(json.dumps(self.spec))

    def command(self, name):
        return [sys.executable, "-c", "from pathlib import Path; import sys; "
                "p=Path(sys.argv[1]); p.open('a').write(sys.argv[2]+' '); "
                "sys.exit(sys.argv[2]=='second' and Path(sys.argv[3]).exists())",
                str(self.log), name, str(self.flag)]

    def objective(self, *args, code=0):
        result = subprocess.run([sys.executable, ROOT / "skills/pstack-run/scripts/objective.py",
                                 "--store", self.store, *args], cwd=self.repo, capture_output=True,
                                text=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr if code == 2 else json.loads(result.stdout)

    def test_recover_then_verify_independent_program_handoff(self):
        initial = self.objective("init", self.plan)
        self.assertEqual(initial["ready"], ["first", "second"])
        self.assertEqual(self.store.stat().st_mode & 0o077, 0)
        self.objective("init", self.plan, code=2)
        self.objective("note", "example", "keep example")
        (self.repo / "feature").touch()
        self.assertTrue(self.objective("status")["dirty"])
        self.objective("run", self.plan, code=2)
        self.commit()
        self.flag.touch()
        failed = self.objective("run", self.plan, code=1)
        self.assertEqual(failed["ready"], ["second"])
        self.assertEqual(failed["remaining"], 4)
        self.assertEqual(failed["notes"], {"example": "keep example"})
        self.flag.unlink()
        done = self.objective("run", self.plan)
        self.assertFalse(done["verified"])
        self.assertEqual(done["pending"], [])
        self.objective("run", self.plan)
        self.assertEqual(self.log.read_text(), "first second second last ")
        caps = ("--available", "watch", "--available", "threads", "--available", "worktrees", "--available", "review")
        args = ("--scope", "program", "--base", initial["base"], "--allow-program", *caps)
        record = self.evidence(args)
        self.objective("verify", self.record, *caps, code=2)
        record["objective"] = initial["digest"]
        self.record.write_text(json.dumps(record))
        self.objective("verify", self.record, code=2)
        self.assertTrue(self.objective("verify", self.record, *caps)["verified"])
        record["reviewer"] = record["author"]
        self.record.write_text(json.dumps(record))
        self.objective("verify", self.record, *caps, code=2)
        (self.repo / "example").write_text("changed")
        self.commit()
        stale = self.objective("status")
        self.assertFalse(stale["notes"])
        self.assertEqual(stale["ready"], ["second", "first"])
        self.assertEqual(len(stale["pending"]), 3)
        self.assertEqual(self.objective("run", self.plan, code=1)["remaining"], 0)
        self.assertEqual(self.log.read_text(), "first second second last second first ")
        self.objective("run", self.plan, code=1)
        self.objective("verify", self.record, *caps, code=2)

    def test_lock_interruption_and_plan_drift(self):
        import fcntl

        self.objective("init", self.plan)
        fd = os.open(self.store, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.assertIn("active", self.objective("run", self.plan, code=2))
        finally:
            os.close(fd)
        path = self.store / "objective.json"
        state = json.loads(path.read_text())
        state.update(active="first", remaining=5)
        path.write_text(json.dumps(state))
        self.assertIn("stopped", self.objective("run", self.plan, code=2))
        self.plan.write_text(json.dumps(dict(self.spec, attempts=9)))
        self.assertIn("changed", self.objective("run", self.plan, "--confirm-stopped", code=2))
        self.assertFalse(self.log.exists())
        self.plan.write_text(json.dumps(self.spec))
        self.assertEqual(self.objective("run", self.plan, "--confirm-stopped")["remaining"], 2)

    def test_invalid_objectives_leave_no_store(self):
        for bad in [dict(attempts=True), dict(timeout=0), dict(attempts=2), dict(checks={}),
                    dict(checks={"a": dict(argv=["x"], after=["a"])}),
                    dict(checks={"a": dict(argv="shell")})]:
            self.plan.write_text(json.dumps(dict(self.spec, **bad)))
            self.objective("init", self.plan, code=2)
            self.assertFalse(self.store.exists())
        self.plan.write_text(json.dumps(self.spec))
        self.store = self.repo / "state"
        self.objective("init", self.plan, code=2)

    def test_timeout_and_dirty_check_never_pass(self):
        self.spec.update(timeout=1, checks={"slow": {"argv": [sys.executable, "-c",
                                                             "import time; time.sleep(30)"]}})
        self.plan.write_text(json.dumps(self.spec))
        self.objective("init", self.plan)
        self.assertEqual(self.objective("run", self.plan, code=1)["results"]["slow"]["status"], "timeout")
        self.store = self.repo.parent / "other"
        self.spec["checks"]["slow"]["argv"] = [sys.executable, "-c", "open('dirty','w').close()"]
        self.plan.write_text(json.dumps(self.spec))
        self.objective("init", self.plan)
        self.assertEqual(self.objective("run", self.plan, code=1)["results"]["slow"]["status"], "changed")
