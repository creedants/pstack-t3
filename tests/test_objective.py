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


class ObjectiveCase(PlannerCase):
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


class ObjectiveTest(ObjectiveCase):
    def test_check_and_receipt_reuse_only_current_passes(self):
        self.flag.touch()
        failed = self.objective("check", self.plan, code=1)
        self.assertFalse(failed["passed"])
        self.assertEqual(self.objective("status", "--brief")["next"], "check")
        self.assertEqual(failed["pending"], ["last", "second"])
        self.flag.unlink()
        proof = self.objective("check", self.plan)
        self.assertTrue(proof["passed"])
        self.assertEqual(self.objective("status", "--brief")["next"], "checks-passed")
        self.assertIn("cannot close", self.objective("verify", self.plan, code=2))
        self.assertEqual(proof["head"], self.git("rev-parse", "HEAD"))
        self.assertEqual(proof["remaining"], 2)
        self.assertEqual(self.objective("receipt", self.plan), proof)
        self.assertEqual(self.objective("check", self.plan), proof)
        self.assertEqual(self.log.read_text(), "first second second last ")
        for private in (str(self.repo), self.spec["goal"], "argv", "verified"):
            self.assertNotIn(private, json.dumps(proof))
        (self.repo / "new").touch()
        self.objective("receipt", self.plan, code=2)
        self.commit()
        stale = self.objective("receipt", self.plan, code=1)
        self.assertFalse(stale["passed"])
        self.assertEqual(stale["checks"], {})
        self.assertEqual(self.log.read_text(), "first second second last ")
        self.plan.write_text(json.dumps(dict(self.spec, goal="replacement")))
        self.objective("receipt", self.plan, code=2)
        self.objective("check", self.plan, code=2)

    def test_missing_plan_checks_cannot_produce_a_pass(self):
        self.objective("init", self.plan)
        path = self.store / "objective.json"
        state = json.loads(path.read_text())
        state["checks"] = {}
        path.write_text(json.dumps(state))
        self.objective("receipt", self.plan, code=2)
        self.assertFalse(self.log.exists())

    def test_fresh_check_spends_remaining_budget_and_clears_old_success(self):
        self.objective("check", self.plan)
        self.flag.touch()
        result = self.objective("check", self.plan, "--fresh", code=1)
        self.assertFalse(result["passed"])
        self.assertIn("last", result["pending"])
        self.assertLess(result["remaining"], 3)
        self.assertEqual(self.objective("receipt", self.plan, code=1), result)

    def test_checkout_lock_excludes_other_stores_but_allows_status(self):
        import fcntl

        self.objective("init", self.plan)
        fd = os.open(self.repo, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertIn("active", self.objective("run", self.plan, code=2))
            self.assertEqual(self.objective("status")["remaining"], 6)
            self.store = self.repo.parent / "second-store"
            self.assertIn("active", self.objective("check", self.plan, code=2))
            self.assertFalse(self.store.exists())
            self.assertFalse(self.log.exists())
        finally:
            os.close(fd)

    def test_entry_stays_within_one_fifth_of_original_size(self):
        self.assertLessEqual((ROOT / "skills/pstack-run/SKILL.md").stat().st_size, 3207 // 5)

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
        self.assertEqual(self.objective("status", "--brief")["next"], "verified")
        record["reviewer"] = record["author"]
        self.record.write_text(json.dumps(record))
        self.objective("verify", self.record, *caps, code=2)
        self.assertEqual(self.objective("status", "--brief")["next"], "verify")
        self.assertEqual(self.objective("status")["history"][-1]["event"], "verification-failed")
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

    def test_resume_repeats_only_checks_without_current_evidence(self):
        for moved in (False, True):
            with self.subTest(moved=moved):
                self.store = self.repo.parent / f"state-{moved}"
                self.log.write_text("")
                self.spec["checks"]["second"]["after"] = ["first"]
                self.spec["checks"]["smoke"] = dict(after=["last"], argv=self.command("smoke"))
                self.plan.write_text(json.dumps(self.spec))
                self.objective("init", self.plan)
                (self.repo / "example").write_text(f"revision-{moved}")
                self.commit()
                self.flag.touch()
                self.objective("run", self.plan, code=1)
                self.flag.unlink()
                if moved:
                    (self.repo / "example").write_text("new revision")
                    self.commit()
                brief = self.objective("status", "--brief")
                self.assertEqual(brief["ready"], ["first" if moved else "second"])
                self.assertFalse(self.objective("run", self.plan)["pending"])
                repeated = ["first"] if moved else []
                self.assertEqual(self.log.read_text().split(),
                                 ["first", "second", *repeated, "second", "last", "smoke"])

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


    def test_parallel_checks_share_budget_and_gate_dependents(self):
        directory = self.repo.parent
        for name, peer in (("first", "second"), ("second", "first")):
            self.spec["checks"][name] = dict(parallel=True, argv=[sys.executable, "-c", """
import pathlib, sys, time
pathlib.Path(sys.argv[1]).touch()
while not pathlib.Path(sys.argv[2]).exists():
    time.sleep(0.02)
""", str(directory / name), str(directory / peer)])
        self.plan.write_text(json.dumps(self.spec))
        self.objective("init", self.plan)
        self.assertEqual(self.objective("status", "--brief")["next"], "implement")
        (self.repo / "change").touch()
        self.commit()
        self.assertEqual(self.objective("status", "--brief")["next"], "run")
        self.objective("run", self.plan, "--jobs", "0", code=2)
        done = self.objective("run", self.plan, "--jobs", "2")
        self.assertEqual(done["remaining"], 3)
        self.assertEqual(self.log.read_text(), "last ")
        history = self.objective("status")["history"]
        self.assertEqual([r["checks"] for r in history if r["event"] == "started"],
                         [["first", "second"], ["last"]])
        self.assertNotIn("argv", json.dumps(history))
        self.assertEqual(self.objective("status", "--brief")["next"], "verify")

    def test_pinned_independent_check_blocks_drift_and_catches_wrong_results(self):
        import hashlib

        oracle = self.repo.parent / "accept.py"
        script = b"from pathlib import Path\nraise SystemExit(Path('example').read_text() != 'correct')\n"
        oracle.write_bytes(script)
        self.spec["checks"] = {"accept": dict(oracle=str(oracle), sha256=hashlib.sha256(script).hexdigest())}
        self.plan.write_text(json.dumps(self.spec))
        initial = self.objective("init", self.plan)
        oracle.write_text("pass")
        self.assertIn("changed", self.objective("run", self.plan, code=2))
        oracle.write_bytes(script)
        failed = self.objective("run", self.plan, code=1)
        self.assertEqual(failed["remaining"], 5)
        self.assertEqual(failed["results"]["accept"]["status"], "failed")
        (self.repo / "example").write_text("correct")
        self.commit()
        caps = ("--available", "watch", "--available", "review", "--available", "worktrees",
                "--available", "threads")
        record = self.evidence(("--base", initial["base"], "--scope", "program", "--allow-program", *caps))
        self.record.write_text(json.dumps(dict(record, objective=initial["digest"])))
        done = self.objective("run", self.plan, "--handoff", self.record, *caps)
        self.assertTrue(done["verified"])
        status = self.objective("status")
        self.assertFalse(status["verified"])
        self.assertEqual(status["history"][-1]["event"], "verified")
        self.assertEqual(status["remaining"], 4)

    def test_changed_parallel_batch_discards_every_pass(self):
        self.spec["checks"]["first"]["argv"] = [sys.executable, "-c", "open('dirty','w').close()"]
        for name in ("first", "second"):
            self.spec["checks"][name]["parallel"] = True
        self.plan.write_text(json.dumps(self.spec))
        self.objective("init", self.plan)
        result = self.objective("run", self.plan, "--jobs", "2", code=1)
        self.assertEqual(len(result["results"]), 2)
        self.assertEqual({r["status"] for r in result["results"].values()}, {"changed"})
        self.assertEqual(self.objective("status", "--brief")["next"], "inspect-worktree")


    def test_recent_results_reorder_only_eligible_checks(self):
        import runpy

        pending = runpy.run_path(str(ROOT / "skills/pstack-run/scripts/objective.py"))["pending"]
        history = [dict(event="finished", check="quick", status="failed")]
        state = dict(checks={"quick": [], "slow": [], "last": ["quick"]}, failures={"quick": 2},
                     history=history, results={name: dict(head="old", seconds=i, status="passed")
                                               for i, name in enumerate(("quick", "slow", "last"))})
        self.assertEqual(pending(state, "new")[0], ["quick", "slow"])
        history.extend(dict(event="finished", check="quick", status="passed") for _ in range(8))
        self.assertEqual(pending(state, "new")[0], ["slow", "quick"])
        self.assertFalse(pending(state, "old")[1])


class RecallTest(PlannerCase):
    def setUp(self):
        super().setUp()
        import sqlite3

        self.database = self.repo.parent / "state with spaces.sqlite"
        db = sqlite3.connect(self.database)
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE projection_projects(project_id, workspace_root, deleted_at);
            CREATE TABLE orchestration_v2_projection_threads(thread_id, project_id, archived_at, deleted_at);
            CREATE TABLE orchestration_v2_projection_messages(message_id, thread_id, role, streaming,
                                                             created_at, payload_json);
            CREATE VIRTUAL TABLE orchestration_v2_message_search USING fts5(text);
            INSERT INTO orchestration_v2_projection_threads VALUES
                ('active',1,NULL,NULL), ('past',1,'yesterday',NULL),
                ('other',2,NULL,NULL), ('removed',1,NULL,'today');
        """)
        db.execute("INSERT INTO projection_projects VALUES (1,?,NULL)", (str(self.repo.resolve()),))
        for i, (thread, role, creator) in enumerate([
                ("active", "user", "user"), ("past", "assistant", "agent"), ("other", "user", "user"),
                ("removed", "assistant", "agent"), ("active", "user", "automation"),
                ("active", "tool", "agent"), ("active", "assistant", "agent")]):
            content = "prefix " * 50 + "release notes" + " suffix" * 50
            payload = json.dumps(dict(text=content, createdBy=creator, private="not included"))
            db.execute("INSERT INTO orchestration_v2_projection_messages VALUES (?,?,?,?,?,?)",
                       (str(i), thread, role, int(i == 6), i, payload))
            db.execute("INSERT INTO orchestration_v2_message_search VALUES (?)", (content,))
        db.commit()
        db.close()

    def recall(self, *args, code=0):
        result = subprocess.run([sys.executable, ROOT / "skills/pstack-run/scripts/recall.py",
                                 "--database", self.database, *args], cwd=self.repo, capture_output=True,
                                text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("not included", result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_archive_search_is_read_only_and_project_scoped(self):
        original = self.database.read_bytes()
        self.assertEqual([r["message"] for r in self.recall("--find", "release")], ["0"])
        results = self.recall("--history", "--find", "RELEASE")
        self.assertEqual([r["message"] for r in results], ["1", "0"])
        self.assertEqual(self.recall("--archived", "--find", "release"), results[:1])
        self.assertLess(len(results[0]["text"]), 300)
        self.assertGreater(len(self.recall("--history", "--message", "1")[0]["text"]), 600)
        for key in ("2", "3", "4", "5", "6"):
            self.assertEqual(self.recall("--history", "--message", key, code=1), [])
        self.assertEqual(self.recall("--message", "1", code=1), [])
        self.assertEqual(self.recall("--find", "release OR secret", code=1), [])
        self.recall("--find", "x", code=2)
        self.assertEqual(self.database.read_bytes(), original)
