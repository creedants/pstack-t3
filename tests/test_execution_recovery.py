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

from tests.test_adaptive_execution import PUBLISH, ROOT, ROUTINE, PlannerCase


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


class RecoveryTest(PlannerCase):
    def test_recovery_limits_ci_retries_to_first_infrastructure_failure_at_same_head(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        record = self.evidence(args)
        for head, cause, attempt, expected in (
            (record["head"], "infrastructure", 1, "retry-failed-job-once"),
            (record["head"], "infrastructure", 2, "investigate"),
            (record["head"], "infrastructure", True, "investigate"),
            (record["head"], "code", 1, "reproduce"),
            (record["head"], "unknown", 1, "investigate"),
            ("other", "infrastructure", 1, "refresh"),
        ):
            record["ciFailure"] = {"head": head, "cause": cause, "attempt": attempt}
            self.record.write_text(json.dumps(record))
            recovery = self.invoke(*args, "--resume", str(self.record))["recovery"]
            self.assertEqual(recovery["ciAction"], expected)
            self.assertIn("ci", recovery["pending"])

    def test_provider_recovery_invalidates_interrupted_proof_and_bounds_retries(self):
        args = (*ROUTINE, *self.project())
        record = self.evidence(args)
        for cause, attempt, expected in (
            ("interrupted", 1, "confirm-stopped-before-retry"),
            ("interrupted", 2, "investigate"),
            ("usage-limit", 1, "check-configured-backups"),
            ("usage-limit", 2, "investigate"),
            ("usage-limit", True, "investigate"),
            ("unknown", 1, "investigate"),
        ):
            record["providerFailure"] = {"head": record["head"], "check": "tests",
                                         "cause": cause, "attempt": attempt}
            self.record.write_text(json.dumps(record))
            self.invoke(*args, "--verify", str(self.record), code=1)
            result = self.invoke(*args, "--resume", str(self.record))["recovery"]
            self.assertEqual(result["providerAction"], expected)
            self.assertEqual(result["pending"], ["tests"])
            self.assertNotIn("providerFailure", result["handoff"])
        record["providerFailure"]["check"] = "unrecognized"
        self.record.write_text(json.dumps(record))
        result = self.invoke(*args, "--resume", str(self.record))["recovery"]
        self.assertEqual(result["providerAction"], "refresh")
        self.assertEqual(result["pending"], list(record["checks"]))


    def test_code_failure_clears_local_results_and_stale_ci_discards_everything(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        record = self.evidence(args)
        record["ciFailure"] = {"head": record["head"], "cause": "code", "attempt": 1}
        self.record.write_text(json.dumps(record))
        resume = (*args, "--resume", str(self.record))
        result = self.invoke(*resume)["recovery"]
        self.assertEqual(result["pending"], ["behavior", "tests", "build", "review", "ci"])
        record["ciFailure"]["head"] = "other"
        self.record.write_text(json.dumps(record))
        result = self.invoke(*resume)["recovery"]
        self.assertEqual(result["pending"], list(record["checks"]))
        self.assertEqual(result["next"], "refresh")
        stale = self.invoke(*resume, "--adaptive", "--catalog", "absent", "--parent", "provider/model")
        self.assertEqual(stale["delegate"], [])
        self.assertNotIn("resolution", stale["strategy"])

    def test_recover_to_is_private_exclusive_and_outside_checkout(self):
        args = (*ROUTINE, *self.project())
        record = self.evidence(args)
        target = self.repo.parent / "recovered.json"
        resume = (*args, "--resume", str(self.record), "--recover-to")
        output = self.invoke(*resume, str(target))["recovery"]
        self.assertEqual(json.loads(target.read_text()), output["handoff"])
        self.assertEqual(target.stat().st_mode & 0o077, 0)
        for path in (self.record, target, self.repo / "private"):
            self.invoke(*resume, str(path), code=2)
        self.assertFalse((self.repo / "private").exists())
        self.assertEqual(json.loads(self.record.read_text()), record)
        alias = self.repo.parent / "alias"
        alias.symlink_to(self.repo, target_is_directory=True)
        self.invoke(*resume, str(alias / "private"), code=2)
        self.invoke(*args, "--recover-to", str(alias), code=2)
        self.invoke(*resume, str(self.repo.parent / "blocked"), "--specialist", code=1)
        self.assertFalse((self.repo.parent / "blocked").exists())


class StrategyTest(PlannerCase):
    def test_effort_responds_to_scope_and_blocked_plans_never_resolve(self):
        self.project()
        args = ("--adaptive", "--risk", "routine", "--base", "HEAD")
        missing = ("--catalog", "absent.json", "--parent", "provider/model")
        small = self.invoke(*args, "--brief", *missing)
        self.assertEqual(small["strategy"], {"suggestedEffort": "low", "roles": {}})
        for i in range(4):
            (self.repo / f"file{i}").touch()
        self.assertEqual(self.invoke(*args)["strategy"]["suggestedEffort"], "medium")
        (self.repo / "security.py").touch()
        blocked = self.invoke(*args, *missing, code=1)
        self.assertEqual(blocked["delegate"], [])
        self.assertEqual(blocked["strategy"]["suggestedEffort"], "high")
        self.invoke(*args, *missing, "--available", "review", code=2)

    def test_batch_resolves_only_pending_roles(self):
        args = (*ROUTINE, *self.project(), "--specialist", "--available", "review", "--available", "specialist")
        self.evidence(args)
        flags = ("--adaptive", "--catalog", str(ROOT / "tests/fixtures/catalog.json"),
                 "--parent", "claudeAgent/claude-opus-5-5")
        result = self.invoke(*args, *flags)
        self.assertEqual(set(result["strategy"]["resolution"]["roles"]), {"verifiers", "how explorer"})
        recovered = self.invoke(*args, *flags, "--resume", str(self.record))
        self.assertEqual(recovered["delegate"], ["review"])
        self.assertEqual(list(recovered["strategy"]["resolution"]["roles"]), ["verifiers"])
        self.assertIn("specialist", recovered["checks"])
        high = self.invoke(*args, "--risk", "high", *flags)
        self.assertEqual(high["strategy"]["roles"]["specialist"], "hardest tasks")
        self.assertEqual(high["strategy"]["suggestedEffort"], "high")
        self.assertIn("rollback", high["checks"])
        self.invoke(*args, "--adaptive", "--catalog", "missing", code=2)


class LearningTest(PlannerCase):
    def test_model_and_class_specific_evidence_preserves_quality_and_cost(self):
        history = self.repo.parent / "pairs.jsonl"
        args = (*ROUTINE, "--adaptive", "--brief", "--history", str(history),
                "--parent", "a/b", "--task-class", "metrics")
        rows = [dict(task=f"a/b:metrics:{i}", arm=arm, defects=0, interventions=0, seconds=n, tokens=n)
                for i in range(3) for arm, n in (("baseline", 8), ("candidate", 4))]

        def decide(data):
            history.write_text("".join(json.dumps(row) + "\n" for row in data))
            return self.invoke(*args)["strategy"]

        self.assertEqual(decide(rows[:4])["suggestedEffort"], "medium")
        self.assertEqual(decide(rows + [dict(rows[0], task="a/b:other:1")])["suggestedEffort"], "low")
        self.assertEqual(decide(rows + [dict(rows[0], task="a/bb:metrics:1")])["history"]["pairs"], 3)
        rows[1]["tokens"] = 100
        self.assertEqual(decide(rows)["suggestedEffort"], "medium")
        for row in rows:
            row["cost_usd"] = row["seconds"] / 100
        self.assertEqual(decide(rows)["suggestedEffort"], "low")
        rows[1]["defects"] = 1
        self.assertEqual(decide(rows)["history"]["reason"], "defects regression")
        del rows[1]["defects"]
        self.assertEqual(decide(rows)["suggestedEffort"], "medium")
        history.write_text("bad JSON")
        self.invoke(*args, code=2)
        high = self.invoke(*args, "--risk", "high", "--available", "review")
        self.assertEqual(high["strategy"]["suggestedEffort"], "high")
        self.assertIn("rollback", high["checks"])

    def test_repeated_interruptions_keep_unresolved_incidents_without_another_retry(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        original = self.evidence(args)
        failure = {"head": original["head"], "cause": "infrastructure", "attempt": 1}
        resume = (*args, "--resume", str(self.record), "--adaptive")
        concurrent = dict(original, ciFailure=failure, providerFailure=dict(failure, check="tests", cause="interrupted"))
        self.record.write_text(json.dumps(concurrent))
        actions = self.invoke(*resume)["recovery"]
        self.assertEqual(actions["providerAction"], "investigate")
        self.assertEqual(actions["ciAction"], "investigate")
        self.record.write_text(json.dumps(dict(original, ciFailure=failure)))
        first = self.invoke(*resume)
        self.assertEqual(first["delegate"], [])
        self.assertEqual(first["recovery"]["next"], "resolve-incidents")
        saved = first["recovery"]["handoff"]
        self.record.write_text(json.dumps(dict(saved, ciFailure=failure)))
        second = self.invoke(*resume)["recovery"]
        self.assertEqual(second["ciAction"], "investigate")
        self.assertEqual(second["unresolved"], ["ci"])
        original["incidents"] = second["handoff"]["incidents"]
        self.record.write_text(json.dumps(original))
        self.assertIn("unresolved ci incident", self.invoke(*args, "--verify", str(self.record), code=1)["missing"])
        original["incidents"]["ci"] = "job logs confirmed recovery"
        self.record.write_text(json.dumps(original))
        self.assertEqual(self.invoke(*args, "--verify", str(self.record))["status"], "complete")
        original["incidents"]["ci"] = True
        self.record.write_text(json.dumps(original))
        self.invoke(*resume, code=2)


class LocalCheckTest(PlannerCase):
    def test_local_check_cannot_suppress_review_or_lose_the_base(self):
        self.project()
        head = self.git("rev-parse", "HEAD")
        args = ("--local-check", head)
        self.assertEqual(self.invoke(*args)["route"], "direct")
        self.invoke("--local-check", "HEAD", code=2)
        self.invoke(*args, "--risk", "routine", code=2)
        (self.repo / "auth.py").touch()
        self.assertIn("rollback", self.invoke(*args, code=1)["checks"])
        (self.repo / "auth.py").unlink()
        for area in ("api", "ui"):
            path = self.repo / "src" / area
            path.mkdir(parents=True)
            (path / "new").touch()
        self.assertEqual(self.invoke(*args, code=1)["scope"], "cross-cutting")
        self.commit()
        self.assertTrue(any("head changed" in issue for issue in self.invoke(*args, code=1)["missing"]))

    def test_local_check_checks_staged_and_unstaged_whitespace(self):
        self.project()
        args = ("--local-check", self.git("rev-parse", "HEAD"))
        (self.repo / "example").write_text("bad  \n")
        self.assertIn("unstaged diff", self.invoke(*args, code=1)["missing"][0])
        self.git("add", "example")
        (self.repo / "example").write_text("fixed\n")
        self.assertIn("staged diff", self.invoke(*args, code=1)["missing"][0])

    def test_resolved_worktree_text_does_not_hide_an_unmerged_index(self):
        import subprocess

        self.project()
        head = self.git("rev-parse", "HEAD")
        blob = self.git("rev-parse", "HEAD:example")
        subprocess.run(["git", "update-index", "--index-info"], cwd=self.repo, check=True,
                       input=f"0 {'0' * len(blob)}\texample\n100644 {blob} 2\texample\n", text=True)
        self.assertIn("unmerged", self.invoke("--local-check", head, code=2))


class InterruptedProgramTest(PlannerCase):
    def test_twelve_revisions_retain_only_current_uninterrupted_evidence(self):
        import subprocess
        import sys

        self.project()
        source = self.repo / "calc.py"
        repeat = 0
        restart = 0
        previous = None
        for step in range(1, 13):
            base = self.git("rev-parse", "HEAD")
            source.write_text(f"def value():\n    return {step}\n")
            (self.repo / "test_calc.py").write_text(
                f"import unittest, calc\nclass Test(unittest.TestCase):\n"
                f"    def test_value(self):\n        self.assertEqual(calc.value(), {step})\n")
            head = self.commit()
            args = (*ROUTINE, "--base", base)
            if previous:
                self.record.write_text(json.dumps(previous))
                stale = self.invoke(*args, "--resume", str(self.record))["recovery"]
                self.assertEqual(stale["next"], "refresh")
                self.assertEqual(len(stale["pending"]), 4)
            record = self.evidence(args)
            commands = {
                "behavior": [sys.executable, "-B", "-c", f"import calc; assert calc.value() == {step}"],
                "tests": [sys.executable, "-B", "-m", "unittest", "test_calc"],
                "build": [sys.executable, "-B", "-c", "compile(open('calc.py').read(), 'calc.py', 'exec')"],
                "diff": ["git", "diff", "--check", base, head],
            }

            def run(name):
                subprocess.run(commands[name], cwd=self.repo, check=True, capture_output=True, timeout=15)
                return {"passed": True, "evidence": " ".join(commands[name])}

            record["checks"] = {name: run(name) for name in commands}
            interrupted = list(commands)[step % len(commands)]
            record["providerFailure"] = dict(head=head, check=interrupted, cause="interrupted", attempt=1)
            self.record.write_text(json.dumps(record))
            result = self.invoke(*args, "--resume", str(self.record))["recovery"]
            self.assertEqual(result["pending"], [interrupted])
            self.assertEqual(result["next"], "resolve-incidents")
            saved = result["handoff"]
            repeat += len(result["pending"])
            restart += len(commands)
            saved["checks"][interrupted] = run(interrupted)
            saved["incidents"]["provider"] = "fixture stopped and interrupted check reran"
            self.record.write_text(json.dumps(saved))
            self.assertEqual(self.invoke(*args, "--verify", str(self.record))["status"], "complete")
            previous = saved
        self.assertEqual((repeat, restart), (12, 48))
