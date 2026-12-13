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
        self.invoke(*args, "--adaptive", "--catalog", "missing", code=2)
