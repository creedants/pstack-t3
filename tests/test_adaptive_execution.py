if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import argparse
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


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
SKILL = ROOT / "skills/pstack-run"
SCRIPT = SKILL / "scripts/route.py"
ROUTINE = ("--scope", "bounded", "--risk", "routine")
REVIEW = ("--available", "review")
PUBLISH = (*REVIEW, "--available", "watch", "--delivery", "merge")


class PlannerCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "project"
        self.repo.mkdir()
        self.record = Path(temp.name) / "handoff.json"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "change")
        return self.git("rev-parse", "HEAD")

    def project(self):
        self.git("init", "-q")
        (self.repo / "example").write_text("before")
        base = self.commit()
        (self.repo / "example").write_text("after")
        self.commit()
        return ("--base", base)

    def invoke(self, *args, code=0, cwd=None):
        proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.repo,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        if code == 2:
            self.assertNotIn("Traceback", proc.stderr)
            self.assertEqual(proc.stdout, "")
            return proc.stderr
        self.assertEqual(proc.stderr, "")
        result = json.loads(proc.stdout)
        self.assertTrue((SKILL / result["instructions"]).is_file())
        self.assertEqual(bool(result["missing"]), code == 1)
        return result

    def evidence(self, args):
        plan = self.invoke(*args)
        record = {key: plan[key] for key in ("route", "delivery", "scope", "risk")}
        record.update(head=plan["changes"]["head"], base=plan["changes"]["base"],
                      author="writer", reviewer="reviewer",
                      checks={key: {"passed": True, "evidence": "observed result"} for key in plan["checks"]})
        self.record.write_text(json.dumps(record))
        return record


class AdaptiveExecutionTest(PlannerCase):
    def test_every_route_preserves_the_review_and_authorization_floor(self):
        plan = runpy.run_path(str(SCRIPT))["plan"]
        capabilities = ("review", "specialist", "threads", "worktrees", "watch")
        cases = itertools.product(
            ("bounded", "cross-cutting", "program"), ("routine", "unknown", "high"),
            ("local", "pr", "merge"), ("auto", "direct", "collaborative", "autonomous"),
            (False, True), (False, True), (False, True), range(1 << len(capabilities)),
        )
        for scope, risk, delivery, prefer, expert, consent, sensitive, mask in cases:
            available = {name for i, name in enumerate(capabilities) if mask & (1 << i)}
            args = argparse.Namespace(scope=scope, risk=risk, delivery=delivery, prefer=prefer,
                                      specialist=expert, allow_program=consent, available=available)
            result = plan(args, {"sensitive": ["auth.py"] if sensitive else []})
            checks = set(result["checks"])
            self.assertTrue({"behavior", "tests", "build", "diff"} <= checks, args)
            if risk == "high" or sensitive:
                self.assertTrue({"review", "rollback"} <= checks, args)
            if delivery == "merge":
                self.assertTrue({"ci", "review"} <= checks, args)
            if result["missing"]:
                continue
            route = result["route"]
            self.assertIn(prefer, ("auto", route), args)
            self.assertTrue(set(result["required"]) <= available, args)
            if route == "direct":
                self.assertEqual((scope, risk, delivery, sensitive, expert),
                                 ("bounded", "routine", "local", False, False), args)
            if route == "autonomous":
                self.assertTrue(consent and scope == "program" and "completion" in checks, args)
            if expert:
                self.assertIn("specialist", checks, args)

    def test_brief_preserves_base_and_checks_and_never_hides_escalation(self):
        self.project()
        args = ("--base", "HEAD", "--risk", "routine")
        initial = self.invoke(*args, "--brief")
        full = self.invoke(*args)
        self.assertEqual(initial["head"], full["changes"]["head"])
        self.assertEqual(initial["checks"], full["checks"])
        self.assertLess(len(json.dumps(initial)), len(json.dumps(full)))
        (self.repo / "security.py").write_text("new")
        self.commit()
        args = ("--base", initial["head"], "--risk", "routine")
        self.assertEqual(self.invoke(*args, "--brief", code=1), self.invoke(*args, code=1))
        self.assertEqual(self.invoke(*args, *REVIEW, "--brief"), self.invoke(*args, *REVIEW))

    def test_head_and_saved_hash_need_only_one_git_process(self):
        from unittest.mock import Mock
        inspect = runpy.run_path(str(SCRIPT))["inspect_changes"]
        head = "a" * 40
        status = f"# branch.oid {head}\0# branch.head (detached)\0? auth file.py\0"
        for base in ("HEAD", head):
            git = Mock(return_value=status.encode())
            inspect.__globals__["git"] = git
            self.assertEqual(inspect(base)["files"], 1)
            git.assert_called_once()

    def test_no_commit_cannot_be_used_as_a_base(self):
        self.git("init", "-q")
        self.assertIn("committed HEAD", self.invoke("--base", "HEAD", code=2))

    def test_direct_is_local_and_does_not_need_git_or_workers(self):
        plan = self.invoke(*ROUTINE)
        self.assertEqual(plan["route"], "direct")
        self.assertEqual(plan["status"], "planned")
        self.assertEqual(plan["checks"], ["behavior", "tests", "build", "diff"])
        self.assertEqual(plan["required"], [])
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_unknown_risk_and_cross_cutting_work_need_review(self):
        for args in (("--scope", "bounded"), ("--scope", "cross-cutting", "--risk", "routine"),
                     (*ROUTINE, "--prefer", "collaborative")):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args, code=1)["missing"], ["missing review"])
                self.assertEqual(self.invoke(*args, *REVIEW)["route"], "collaborative")

    def test_explicit_preference_cannot_bypass_high_risk_review(self):
        plan = self.invoke("--scope", "bounded", "--risk", "high", "--prefer", "direct", *REVIEW, code=1)
        self.assertIn("rollback", plan["checks"])
        self.assertIn("review", plan["checks"])
        self.assertIn("conflicts", plan["missing"][0])

    def test_specialist_is_distinct_from_review(self):
        args = (*ROUTINE, "--specialist", *REVIEW)
        self.assertEqual(self.invoke(*args, code=1)["missing"], ["missing specialist"])
        self.assertIn("specialist", self.invoke(*args, "--available", "specialist")["checks"])

    def test_program_requires_both_consent_and_capabilities(self):
        args = ("--scope", "program", *REVIEW, "--available", "threads", "--available", "watch")
        blocked = self.invoke(*args, code=1)
        self.assertEqual(blocked["missing"], ["program authorization", "missing worktrees"])
        plan = self.invoke(*args, "--allow-program", "--available", "worktrees")
        self.assertEqual(plan["route"], "autonomous")
        self.assertIn("completion", plan["checks"])
        self.assertEqual(plan["delivery"], "local")

    def test_publication_needs_base_and_watch_even_when_routine(self):
        plan = self.invoke(*ROUTINE, "--delivery", "pr", *REVIEW, code=1)
        self.assertEqual(plan["missing"], ["Git base", "missing watch"])
        self.assertNotIn("ci", plan["checks"])
        self.assertIn("ci", self.invoke(*ROUTINE, *self.project(), *PUBLISH)["checks"])

    def test_sensitive_path_rename_and_new_file_escalate_from_a_subdirectory(self):
        self.project()
        (self.repo / "auth.py").write_text("old")
        base = self.commit()
        self.git("mv", "auth.py", "other.py")
        sub = self.repo / "migrations"
        sub.mkdir()
        (sub / "line\nbreak").write_text("new")
        plan = self.invoke(*ROUTINE, "--base", base, cwd=sub, code=1)
        self.assertEqual(plan["changes"]["sensitive"], ["auth.py", "migrations/line\nbreak"])
        self.assertEqual(plan["changes"]["files"], 3)
        self.assertEqual(plan["route"], "collaborative")
        self.assertIn("rollback", plan["checks"])

    def test_unstaged_reversal_does_not_hide_staged_authorization_edits(self):
        self.project()
        path = self.repo / "permissions.py"
        path.write_text("old")
        base = self.commit()
        path.write_text("new")
        self.git("add", path.name)
        path.write_text("old")
        plan = self.invoke(*ROUTINE, "--base", base, code=1)
        self.assertEqual(plan["changes"]["sensitive"], [path.name])

    def test_head_fast_path_keeps_both_sides_of_pending_rename_and_untracked_files(self):
        self.project()
        (self.repo / "security.py").write_text("original")
        head = self.commit()
        self.git("config", "status.showUntrackedFiles", "no")
        self.git("mv", "security.py", "plain.py")
        (self.repo / "auth.py").write_text("new")
        for base in ("HEAD", head):
            plan = self.invoke(*ROUTINE, "--base", base, code=1)
            self.assertEqual(plan["changes"], {"head": head, "base": head, "files": 3,
                                               "sensitive": ["auth.py", "security.py"]})

    def test_committed_and_local_paths_are_counted_once(self):
        base = self.project()
        (self.repo / "example").write_text("more")
        (self.repo / "deploy.sh").write_text("new")
        self.commit()
        (self.repo / "deploy.sh").unlink()
        plan = self.invoke(*ROUTINE, *base, code=1)
        self.assertEqual(plan["changes"]["files"], 2)
        self.assertEqual(plan["changes"]["sensitive"], ["deploy.sh"])

    def test_template_starts_incomplete_and_preserves_head(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        record = json.loads(subprocess.check_output(
            [sys.executable, str(SCRIPT), *args, "--template"], cwd=self.repo))
        self.assertEqual(record["head"], self.git("rev-parse", "HEAD"))
        self.assertEqual(record["checks"]["ci"], {"passed": False, "evidence": ""})
        self.record.write_text(json.dumps(record))
        result = self.invoke(*args, "--verify", str(self.record), code=1)
        self.assertIn("review did not pass", result["missing"])

    def test_nonexistent_base_and_bad_input_fail_explicitly(self):
        self.project()
        self.invoke(*ROUTINE, "--base", "--help", code=2)
        self.record.write_text("[")
        self.invoke(*ROUTINE, "--base", "HEAD", "--verify", str(self.record), code=2)
        self.invoke(*ROUTINE, "--verify", str(self.record), code=2)

    def test_handoff_rejects_dirty_and_stale_work(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        self.evidence(args)
        verify = (*args, "--verify", str(self.record))
        self.assertEqual(self.invoke(*verify)["status"], "complete")
        (self.repo / "new").write_text("extra")
        self.assertIn("working tree has uncommitted changes", self.invoke(*verify, code=1)["missing"])
        self.commit()
        self.assertIn("stale or missing head", self.invoke(*verify, code=1)["missing"])

    def test_evidence_cannot_substitute_truthy_values_or_self_review(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        record = self.evidence(args)
        record.update(reviewer=" writer ", base="wrong", delivery="local")
        record["checks"]["ci"]["passed"] = "true"
        record["checks"]["tests"]["evidence"] = " "
        del record["checks"]["behavior"]
        self.record.write_text(json.dumps(record))
        result = self.invoke(*args, "--verify", str(self.record), code=1)
        self.assertCountEqual(result["missing"], [
            "stale or missing base", "wrong or missing delivery", "ci did not pass",
            "behavior did not pass", "tests lacks evidence", "distinct author and reviewer identities required",
        ])

    def test_empty_publication_cannot_be_marked_complete(self):
        self.project()
        args = (*ROUTINE, "--base", "HEAD", *PUBLISH)
        self.evidence(args)
        result = self.invoke(*args, "--verify", str(self.record), code=1)
        self.assertIn("no changes to publish", result["missing"])

    def test_auto_groups_tests_with_code_but_separates_packages(self):
        self.project()
        for name in ("src/cart/item.py", "tests/test_item.py", "docs/cart.md"):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")
        args = ("--base", "HEAD", "--risk", "routine")
        direct = self.invoke(*args)
        self.assertEqual((direct["scope"], direct["delegate"]), ("bounded", []))
        (self.repo / "src/stock").mkdir()
        (self.repo / "src/stock/item.py").touch()
        blocked = self.invoke(*args, code=1)
        self.assertEqual(blocked["scope"], "cross-cutting")
        self.assertEqual(blocked["missing"], ["missing review"])
        self.assertEqual(self.invoke(*args, *REVIEW)["delegate"], ["review"])
        self.assertEqual(self.invoke(*args, *REVIEW, "--specialist", "--available", "specialist")["delegate"],
                         ["review", "specialist"])

    def test_auto_never_assumes_risk_or_program_consent(self):
        self.assertEqual(self.invoke(code=1)["missing"], ["missing review"])
        self.project()
        (self.repo / "auth.py").touch()
        result = self.invoke("--base", "HEAD", "--risk", "routine", code=1)
        self.assertIn("rollback", result["checks"])
        self.assertEqual(result["route"], "collaborative")

    def test_resuming_same_commit_reuses_only_supported_evidence(self):
        args = (*ROUTINE, *self.project(), *PUBLISH)
        record = self.evidence(args)
        record["checks"]["build"]["passed"] = "true"
        record["checks"]["diff"]["evidence"] = " "
        self.record.write_text(json.dumps(record))
        recovered = self.invoke(*args, "--resume", str(self.record))["recovery"]
        self.assertEqual(recovered["next"], "build")
        self.assertEqual(recovered["pending"], ["build", "diff", "review", "ci"])
        self.assertEqual(recovered["handoff"]["checks"]["tests"], record["checks"]["tests"])
        self.assertEqual(recovered["handoff"]["reviewer"], "")
        self.assertEqual(json.loads(self.record.read_text()), record)

    def test_resume_keeps_review_and_discards_proof_on_dirty_or_changed_head(self):
        args = (*ROUTINE, *self.project())
        record = self.evidence((*args, *REVIEW, "--prefer", "collaborative"))
        resume = (*args, "--resume", str(self.record))
        self.assertEqual(self.invoke(*resume, code=1)["missing"], ["missing review"])
        self.invoke(*resume, "--prefer", "direct", code=2)
        self.invoke(*resume, "--delivery", "merge", code=2)
        (self.repo / "new").touch()
        for attempt in range(2):
            result = self.invoke(*resume, *REVIEW)
            self.assertEqual(result["route"], "collaborative")
            self.assertEqual(result["recovery"]["pending"], list(record["checks"]))
            if attempt == 0:
                self.commit()

    def test_resume_preserves_program_and_specialist_without_restoring_permission(self):
        args = (*self.project(), "--scope", "program", "--allow-program", "--specialist", *REVIEW,
                "--available", "watch", "--available", "threads", "--available", "worktrees",
                "--available", "specialist")
        self.evidence(args)
        result = self.invoke(*ROUTINE, "--base", "HEAD^", "--resume", str(self.record), code=1)
        self.assertEqual(result["route"], "autonomous")
        self.assertIn("program authorization", result["missing"])
        self.assertIn("missing specialist", result["missing"])
        self.assertNotIn("recovery", result)

    def test_focus_follows_transitive_relative_imports_and_invalidates_cached_edges(self):
        self.project()
        for name, content in {
            "src/cart/total.py": "value = 1",
            "src/cart/view.py": "from .total import value",
            "tests/test_cart.py": "from cart import view\nraise RuntimeError('never execute')",
            "tests/test_other.py": "import other",
        }.items():
            path = self.repo / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(content)
        self.commit()
        (self.repo / "src/cart/total.py").write_text("value = 2")
        (self.repo / "notes.md").touch()
        cache = self.repo.parent / "index"
        args = (*ROUTINE, "--focus", "--base", "HEAD", "--cache-dir", str(cache))
        focus = self.invoke(*args, cwd=self.repo / "tests")["focus"]
        self.assertEqual(focus, {"first": ["tests/test_cart.py"], "suiteRequired": True, "reused": 0})
        self.assertEqual(self.invoke(*args)["focus"]["reused"], 4)
        (self.repo / "src/cart/view.py").write_text("import other")
        self.commit()
        (self.repo / "src/cart/total.py").write_text("value = 3")
        result = self.invoke(*args)["focus"]
        self.assertEqual(result["first"], [])
        self.assertEqual(result["reused"], 2)
        next(cache.iterdir()).write_text("{")
        self.assertEqual(self.invoke(*args)["focus"]["reused"], 0)

    def test_focus_rejects_in_tree_cache_and_falls_back_on_unreadable_graph(self):
        self.project()
        (self.repo / "module.py").write_text("bad syntax!!")
        args = (*ROUTINE, "--focus", "--base", "HEAD")
        self.invoke(*args, "--cache-dir", str(self.repo / "local"), code=2)
        self.assertFalse((self.repo / "local").exists())
        self.assertEqual(self.invoke(*args)["focus"]["first"], [])
        (self.repo / "unmapped.md").touch()
        self.assertTrue(self.invoke(*args)["focus"]["suiteRequired"])
