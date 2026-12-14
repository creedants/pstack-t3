#!/usr/bin/env python3
"""Compare planner processes and role lookups. Run from the checkout to measure."""

import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import runpy
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "skills/pstack-run/scripts/route.py"
ROLES = ROOT / "skills/pstack-runtime/scripts/roles.py"
CATALOG = ROOT / "tests/fixtures/catalog.json"
# Share validation and pairing semantics with the installed planner.
paired_results = runpy.run_path(str(ROUTE.with_name("observations.py")))["paired_results"]


def regressions(report, limit):
    """Only compare matched measurements within this run."""
    if "roles" in report:
        roles = report["roles"]
        if roles["batched"]["median_ms"] > roles["separate"]["median_ms"]:
            yield "batched roles slower than separate calls"
        for case in ("plan", "inspect"):
            times = report[case]
            if "baseline" in times and times["current"]["median_ms"] > times["baseline"]["median_ms"] * (1 + limit / 100):
                yield f"{case} median exceeds baseline by more than {limit:g}%"
    else:
        for name, row in report.items():
            if row["pairs"] and row["candidate"] > row["baseline"] * (1 + limit / 100):
                yield f"{name} exceeds baseline by more than {limit:g}%"


def compare(cases, runs):
    """Warm up, alternate order, and refuse to time different decisions."""
    samples = {name: [] for name in cases}
    unset = object()
    expected = unset
    for index in range(runs + 1):
        for name in (list(cases) if index % 2 else reversed(cases)):
            start = time.perf_counter_ns()
            result = cases[name]()
            elapsed = (time.perf_counter_ns() - start) / 1e6
            if expected is unset:
                expected = result
            elif result != expected:
                raise ValueError(f"{name} output differs. Check for a changing worktree or a regression.")
            if index:
                samples[name].append(elapsed)
    return {name: {"median_ms": round(statistics.median(values), 2),
                   "p95_ms": round(sorted(values)[math.ceil(.95 * runs) - 1], 2)}
            for name, values in samples.items()}


def routing_sample(run):
    """Count requested roles on fixed tasks without launching agents."""
    cases = {
        "local": (("--risk", "routine"), "direct", []),
        "unknown": ((), "collaborative", ["review"]),
        "coupled": (("--scope", "cross-cutting", "--risk", "routine"), "collaborative", ["review"]),
        "expert": (("--specialist",), "collaborative", ["review", "specialist"]),
    }
    sample = {}
    for name, (options, expected, roles) in cases.items():
        result = json.loads(run(ROUTE, "--available", "review", "--available", "specialist", *options))
        selected = [role for role in result["required"] if role in ("review", "specialist")]
        if (result["route"], selected) != (expected, roles):
            raise ValueError(f"unexpected routing decision for {name}")
        sample[name] = {"route": result["route"], "requested_roles": len(selected)}
    return sample


# Replay complete changed-path sets from merged work without requiring Git history.
WORKLOADS = {
    "build-758": (["scripts/build.py", "tests/test_build.py", "changes/pstack-t3%2Fd118-2.md"],
                  "direct", False),
    "release-736": (["scripts/release.py", "tests/release_tests/support.py", "tests/release_tests/test_rollover.py",
                     "tests/test_brigade.py", "changes/pstack-t3%2Fd92-2.md"], "collaborative", True),
    "runtime-740": (["changes/pstack-t3%2Fd96.md", "docs/how-it-works.md", "scripts/_check/tree.py",
                     "skills/pstack-runtime/SKILL.md", "skills/pstack-runtime/vocabulary.md",
                     "t3/added/pstack-runtime/vocabulary.md", "t3/runtime.md", "tests/check_tests/test_tree_rules.py",
                     "tests/pstack_t3/support.py", "tests/pstack_t3/test_runtime_docs.py",
                     "tests/pstack_t3/test_verify_docs.py", "tests/test_pstack_t3.py"], "collaborative", False),
}


def replay(directory):
    """Measure actual CLI output size and enforce review and rollback on known changes."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=directory, XDG_CONFIG_HOME=directory, GIT_CONFIG_NOSYSTEM="1")
    results = {}
    for task, (paths, route, rollback) in WORKLOADS.items():
        repo = Path(directory) / task
        repo.mkdir()
        def run(*args):
            return subprocess.check_output(args, cwd=repo, env=env, timeout=30)

        run("git", "init", "-q")
        run("git", "-c", "user.name=test", "-c", "user.email=test@example.org",
            "commit", "--allow-empty", "-qm", "base")
        for name in paths:
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        args = (sys.executable, ROUTE, "--base", "HEAD", "--risk", "routine", "--available", "review")
        full = run(*args)
        brief = run(*args, "--brief")
        plan, short = json.loads(full), json.loads(brief)
        adaptive = json.loads(run(*args, "--adaptive"))
        expected_effort = "low" if route == "direct" else "high"
        if (adaptive["strategy"]["suggestedEffort"] != expected_effort
                or adaptive["checks"] != plan["checks"] or adaptive["delegate"] != plan["delegate"]):
            raise ValueError(f"unexpected adaptive decision for {task}")
        checks = ["behavior", "tests", "build", "diff"]
        if route != "direct":
            checks.append("review")
        if rollback:
            checks.append("rollback")
        if (plan["changes"]["files"] != len(paths) or plan["route"] != route or plan["checks"] != checks
                or short["route"] != route or short["checks"] != checks
                or (route != "direct" and short != plan)):
            raise ValueError(f"unexpected plan for {task}")
        results[task] = {"route": route, "checks": checks, "effort": expected_effort,
                         "full_bytes": len(full), "brief_bytes": len(brief)}
    return results


def benchmark(args, directory):
    env = dict(os.environ, XDG_CONFIG_HOME=directory, HOME=directory)

    def run(*argv, cwd=None):
        return subprocess.check_output([sys.executable, *argv], env=env, cwd=cwd, timeout=60)

    def roles(*names):
        flags = [flag for name in names for flag in ("--role", name)]
        return json.loads(run(ROLES, "show", "--cwd", directory, "--catalog", CATALOG,
                              "--parent", "claudeAgent/claude-opus-5-5", *flags, cwd=directory))["roles"]

    names = ("bug-fix", "judgment and prose", "verifiers")
    report = {"python": sys.version.split()[0], "runs": args.runs, "base": args.base}
    report["routing"] = routing_sample(run)
    report["workloads"] = replay(directory)
    report["startup"] = compare({"default": lambda: run("-c", "pass"),
                                 "no_site": lambda: run("-S", "-c", "pass")}, args.runs)
    for name, flags in (("plan", ()), ("inspect", ("--base", args.base))):
        options = ("--scope", "bounded", "--risk", "routine", "--available", "review", *flags)
        cases = {"current": lambda: json.loads(run(ROUTE, *options)),
                 "no_site": lambda: json.loads(run("-S", ROUTE, *options))}
        if args.baseline:
            cases["baseline"] = lambda: json.loads(run(args.baseline, *options))
        report[name] = compare(cases, args.runs)
    report["roles"] = compare({"separate": lambda: {name: roles(name)[name] for name in names},
                               "batched": lambda: roles(*names)}, args.runs)
    return report


def require_win(rows):
    """Accept more solved tasks or a material efficiency gain at equal quality."""
    report = paired_results(rows, strict_quality=True)
    count = len(rows) // 2
    if count < 4:
        raise ValueError("need at least four paired tasks")
    metrics = ("seconds", "tokens")
    if any(report[key]["pairs"] != count for key in metrics):
        raise ValueError("need complete seconds and tokens")
    solved = {arm: sum(row["arm"] == arm and row["defects"] == 0 for row in rows)
              for arm in ("baseline", "candidate")}
    if solved["candidate"] > solved["baseline"]:
        return report
    # Equal pair counts let us compare exact totals without rounding the means.
    totals = [(sum(Fraction(row[key]) for row in rows if row["arm"] == "baseline"),
               sum(Fraction(row[key]) for row in rows if row["arm"] == "candidate")) for key in metrics]
    if all(b <= a for a, b in totals) and any(a and b * 10 <= a * 9 for a, b in totals):
        return report
    raise ValueError("no additional solved task or 10% gain without a regression in the other metric")


def release_gate(rows, revision):
    """Require the same advantage in independent batches of matched engineering tasks."""
    batches = {}
    tasks = {}
    evidence = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("model") != "codex/gpt-6.3-astra" or row.get("revision") != revision:
            raise ValueError("expected GPT-6.3 Astra on the candidate revision")
        sample = row.copy()
        sample.pop("model")
        sample.pop("revision")
        batch, kind, proof = (sample.pop(key, None) for key in ("batch", "kind", "proof"))
        task = sample.get("task")
        if not all(isinstance(value, str) and value.strip() == value and value
                   for value in (batch, kind, proof, task)):
            raise ValueError("each run needs a batch, kind, unique proof and task")
        if kind not in {"fix", "feature", "refactor", "review", "recovery"}:
            raise ValueError(f"unknown engineering task kind: {kind}")
        if proof in evidence:
            raise ValueError("duplicate run proof")
        evidence.add(proof)
        if tasks.setdefault(task, (batch, kind)) != (batch, kind):
            raise ValueError("tasks must be distinct across batches and paired within one kind")
        batches.setdefault(batch, []).append(sample)

    if len(batches) < 2:
        raise ValueError("need at least two independent batches")
    common = {"seconds", "tokens", "solved"}
    results = {}
    for batch, samples in batches.items():
        if len({tasks[row["task"]][1] for row in samples}) < 3:
            raise ValueError(f"{batch} needs at least three engineering task kinds")
        report = require_win(samples)
        pairs = len(samples) // 2
        wins = set()
        for key in ("seconds", "tokens"):
            if any(row[key] <= 0 for row in samples):
                raise ValueError(f"need positive {key}")
            before, after = (sum(Fraction(row[key]) for row in samples if row["arm"] == arm)
                             for arm in ("baseline", "candidate"))
            if after > before:
                raise ValueError(f"{batch} regressed on {key}")
            if after * 10 <= before * 9 and report[key]["improved"] * 2 > pairs:
                wins.add(key)
        if any(row["defects"] for row in samples if row["arm"] == "candidate"):
            raise ValueError(f"{batch} has unsolved candidate tasks")
        if report["defects"]["improved"]:
            wins.add("solved")
        common &= wins
        results[batch] = sorted(wins)
    if not common:
        raise ValueError("no consistent advantage across batches")
    return {"advantages": sorted(common), "batches": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=21)
    parser.add_argument("--baseline", type=Path, help="Trusted earlier route.py to execute on the same checkout")
    parser.add_argument("--base", default="HEAD", help="Git revision for both planners")
    parser.add_argument("--observations", type=Path, help="Summarize paired completed tasks instead of timing commands")
    parser.add_argument("--require-win", action="store_true",
                        help="Require strict quality and more solved tasks or a 10%% efficiency win.")
    parser.add_argument("--strict-quality", action="store_true",
                        help="Require complete defect and intervention counts and reject any per-task increase.")
    parser.add_argument("--max-regression-pct", type=float, metavar="N",
                        help="Fail on paired increases above N percent or slower batched role lookup.")
    args = parser.parse_args()
    if args.require_win and not args.observations:
        parser.error("--require-win requires --observations")
    if args.strict_quality and not args.observations:
        parser.error("--strict-quality requires --observations")
    limit = args.max_regression_pct
    if limit is not None and (not math.isfinite(limit) or limit < 0):
        parser.error("--max-regression-pct must be finite and nonnegative")
    if args.runs < 1:
        parser.error("--runs must be positive")
    try:
        if args.observations:
            rows = args.observations.read_text(encoding="utf-8").splitlines()
            data = [json.loads(line) for line in rows if line.strip()]
            report = require_win(data) if args.require_win else paired_results(data, strict_quality=args.strict_quality)
        else:
            with tempfile.TemporaryDirectory() as directory:
                report = benchmark(args, directory)
    except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, allow_nan=False))
    if limit is not None:
        failures = list(regressions(report, limit))
        if failures:
            sys.exit("\n".join(failures))


if __name__ == "__main__":
    main()
