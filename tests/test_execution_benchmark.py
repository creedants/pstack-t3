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
import tempfile
import unittest

from scripts.benchmark_execution import compare, paired_results, regressions, replay, require_win, routing_sample, release_gate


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


class ExecutionBenchmarkTest(unittest.TestCase):
    def test_release_needs_repeatable_wins_on_distinct_engineering_work(self):
        rows = [dict(batch=batch, task=batch + kind, kind=kind, arm=arm, revision="rev",
                     model="codex/gpt-6.3-astra", proof=f"{batch}/{kind}/{arm}",
                     defects=0, interventions=0, seconds=seconds, tokens=100)
                for batch in ("a", "b") for kind in ("fix", "feature", "recovery", "review")
                for arm, seconds in (("baseline", 10), ("candidate", 9))]
        self.assertEqual(release_gate(rows, "rev")["advantages"], ["seconds"])
        for bad in (rows[:8], rows[:-1], [], rows + rows):
            with self.assertRaises(ValueError):
                release_gate(bad, "rev")
        for change in (dict(revision="stale"), dict(model="other"), dict(interventions=1),
                       dict(defects=1), dict(tokens=101), dict(tokens=None), dict(seconds=0),
                       dict(proof=rows[0]["proof"]), dict(task="bfix"), dict(kind="toy")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                release_gate([rows[0], dict(rows[1], **change), *rows[2:]], "rev")
        different = [dict(row, seconds=10, tokens=85) if row["batch"] == "b"
                     and row["arm"] == "candidate" else row for row in rows]
        outlier = [dict(row, seconds=1 if row["kind"] == "fix" else 10)
                   if row["arm"] == "candidate" else row for row in rows]
        for bad in (different, outlier):
            with self.assertRaisesRegex(ValueError, "consistent advantage"):
                release_gate(bad, "rev")
        solved = [dict(row, seconds=10, defects=int(row["arm"] == "baseline"
                       and row["kind"] == "fix")) for row in rows]
        self.assertEqual(release_gate(solved, "rev")["advantages"], ["solved"])

    def test_win_requires_complete_pairs_and_a_material_gain(self):
        rows = [dict(task=str(i), arm=arm, defects=0, interventions=0, seconds=10, tokens=n)
                for i in range(4) for arm, n in (("baseline", 100), ("candidate", 90))]
        self.assertEqual(require_win(rows)["tokens"]["pairs"], 4)
        with self.assertRaisesRegex(ValueError, "four paired"):
            require_win(rows[:-2])
        rows[1]["seconds"] = 11
        with self.assertRaisesRegex(ValueError, "10%"):
            require_win(rows)
        rows[0]["defects"] = 2
        rows[1]["defects"] = 1
        with self.assertRaisesRegex(ValueError, "10%"):
            require_win(rows)
        rows[1]["defects"] = 0
        require_win(rows)
        rows[3]["interventions"] = 1
        with self.assertRaisesRegex(ValueError, "interventions increased"):
            require_win(rows)
        rows[3]["interventions"] = 0
        del rows[3]["seconds"]
        with self.assertRaisesRegex(ValueError, "complete seconds"):
            require_win(rows)

    def test_preserves_zero_and_matches_metrics_only_within_task(self):
        rows = [
            {"task": "one", "arm": "baseline", "tokens": 10, "launches": 2},
            {"task": "two", "arm": "candidate", "tokens": 30, "cost_usd": 1},
            {"task": "two", "arm": "baseline", "launches": 3},
            {"task": "one", "arm": "candidate", "tokens": 5, "launches": 0},
        ]
        report = paired_results(rows)
        self.assertEqual(report["tokens"], {"pairs": 1, "improved": 1, "unchanged": 0, "regressed": 0, "baseline": 10, "candidate": 5, "change_pct": -50})
        self.assertEqual(report["launches"], {"pairs": 1, "improved": 1, "unchanged": 0, "regressed": 0, "baseline": 2, "candidate": 0, "change_pct": -100})
        self.assertEqual(report["cost_usd"], {"pairs": 0, "improved": 0, "unchanged": 0, "regressed": 0, "baseline": None, "candidate": None, "change_pct": None})

    def test_strict_quality_detects_regression_hidden_by_a_better_average(self):
        rows = [{"task": str(i), "arm": arm, "defects": defects, "interventions": 0}
                for i, pair in enumerate([(4, 0), (0, 1), (0, 0)])
                for arm, defects in zip(("baseline", "candidate"), pair)]
        report = paired_results(rows)["defects"]
        self.assertEqual([report[k] for k in ("improved", "unchanged", "regressed")], [1, 1, 1])
        with self.assertRaisesRegex(ValueError, "defects increased on 1"):
            paired_results(rows, strict_quality=True)
        rows[3]["defects"] = 0
        self.assertEqual(paired_results(rows, strict_quality=True)["defects"]["unchanged"], 2)
        del rows[0]["interventions"]
        with self.assertRaisesRegex(ValueError, "complete interventions"):
            paired_results(rows, strict_quality=True)

    def test_changes_use_paired_means_and_do_not_emit_infinity(self):
        rows = [
            {"task": "a", "arm": "baseline", "tokens": 20, "seconds": 1e-310, "launches": 0},
            {"task": "a", "arm": "candidate", "tokens": 10, "seconds": 1, "launches": 1},
            {"task": "b", "arm": "baseline", "tokens": 80},
            {"task": "b", "arm": "candidate", "tokens": 140},
        ]
        report = paired_results(rows)
        self.assertEqual(report["tokens"]["change_pct"], 50)
        self.assertIsNone(report["seconds"]["change_pct"])
        self.assertIsNone(report["launches"]["change_pct"])
        self.assertEqual(len(list(regressions(report, 50))), 2)
        self.assertEqual(len(list(regressions(report, 49))), 3)

    def test_regression_gate_compares_same_run_and_respects_threshold(self):
        times = {"baseline": {"median_ms": 100}, "current": {"median_ms": 125}}
        report = {"plan": times, "inspect": times,
                  "roles": {"batched": {"median_ms": 3}, "separate": {"median_ms": 9}}}
        self.assertEqual(list(regressions(report, 25)), [])
        report["roles"]["batched"]["median_ms"] = 10
        self.assertEqual(len(list(regressions(report, 20))), 3)

    def test_bad_observations_do_not_look_like_improvements(self):
        one = {"task": "one", "arm": "baseline"}
        two = {"task": "one", "arm": "candidate"}
        for rows in ([], [one], [one, one, two], [one, dict(two, defects=False)],
                     [one, dict(two, seconds=float("nan"))], [one, dict(two, tokens=-1)],
                     [one, dict(two, interventions=0.1)], [one, dict(two, token=1)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                paired_results(rows)

    def test_routing_sample_rejects_missing_review_even_when_route_matches(self):
        def no_review(*args):
            if "--risk" in args:
                return '{"route": "direct", "required": []}'
            return '{"route": "collaborative", "required": []}'

        with self.assertRaisesRegex(ValueError, "unexpected routing decision for unknown"):
            routing_sample(no_review)

    def test_divergent_decisions_abort_comparison(self):
        with self.assertRaisesRegex(ValueError, "output differs"):
            compare({"old": lambda: {"review": True}, "new": lambda: {"review": False}}, 1)

    def test_replay_shortens_only_routine_output(self):
        with tempfile.TemporaryDirectory() as directory:
            results = replay(directory)
        routine = results["build-758"]
        self.assertLess(routine["brief_bytes"], routine["full_bytes"])
        for key in ("runtime-740", "release-736"):
            self.assertEqual(results[key]["brief_bytes"], results[key]["full_bytes"])
            self.assertIn("review", results[key]["checks"])
        self.assertIn("rollback", results["release-736"]["checks"])

    def test_warmup_and_alternating_order(self):
        calls = []

        def invoke(label):
            calls.append(label)
            return {}

        result = compare({"a": lambda: invoke("a"), "b": lambda: invoke("b")}, 2)
        self.assertEqual(calls, ["b", "a", "a", "b", "b", "a"])
        self.assertEqual(set(result["a"]), {"median_ms", "p95_ms"})


class WorkflowComparisonTest(unittest.TestCase):
    def test_matched_costs_zero_and_missing_billing(self):
        from scripts.compare_workflows import compare

        rows = [dict(task=task, arm=arm, tokens=100, cached=70, output=5, checks=3, defects=0,
                     mutants=2, missed=1, seconds=1, cost_usd=0, interventions=0)
                for task in ("x", "y") for arm in "ABCD"]
        rows[0]["cost_usd"] = None
        report = compare(rows)
        self.assertIsNone(report["A"]["mean_cost_usd"])
        self.assertEqual(report["B"]["mean_cost_usd"], 0)
        self.assertEqual(report["D"]["mean_uncached_plus_output"], 30)
        self.assertEqual(report["C"]["missed"], 2)
        for invalid in ([], rows[:-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                compare(invalid)
        for bad in (dict(checks=4), dict(cached=99), dict(missed=3), dict(tokens=True),
                    dict(cost_usd=float("nan")), dict(seconds=-1)):
            with self.assertRaises(ValueError):
                compare([dict(rows[0], **bad), *rows[1:]])
