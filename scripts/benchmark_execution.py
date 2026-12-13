#!/usr/bin/env python3
"""Compare planner processes and role lookups. Run from the checkout to measure."""

import argparse
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "skills/pstack-run/scripts/route.py"
ROLES = ROOT / "skills/pstack-runtime/scripts/roles.py"
CATALOG = ROOT / "tests/fixtures/catalog.json"
METRICS = ("tokens", "seconds", "launches", "cost_usd", "defects", "interventions")


def paired_results(rows):
    """Compare completed tasks only when both arms have observations for a metric."""
    pairs = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("task"), str) or not row["task"].strip():
            raise ValueError("each observation needs a task name")
        arm = row.get("arm")
        unknown = row.keys() - {"task", "arm", *METRICS}
        if unknown:
            raise ValueError(f"unknown measurement {sorted(unknown)[0]}")
        pair = pairs.setdefault(row["task"], {})
        if arm not in ("baseline", "candidate") or arm in pair:
            raise ValueError("each task needs one baseline and one candidate")
        for key in METRICS:
            value = row.get(key)
            if value is None:
                continue
            if type(value) not in (int, float) or value < 0 or not math.isfinite(value):
                raise ValueError(f"invalid {key}")
            if key not in ("seconds", "cost_usd") and type(value) is not int:
                raise ValueError(f"{key} must be an integer")
        pair[arm] = row
    if not pairs or any(len(pair) != 2 for pair in pairs.values()):
        raise ValueError("each task needs one baseline and one candidate")
    report = {}
    for key in METRICS:
        matched = [pair for pair in pairs.values() if all(row.get(key) is not None for row in pair.values())]
        report[key] = {"pairs": len(matched)}
        for arm in ("baseline", "candidate"):
            report[key][arm] = statistics.mean(p[arm][key] for p in matched) if matched else None
        before, after = report[key]["baseline"], report[key]["candidate"]
        # Divide before scaling to avoid overflowing when both means are large.
        delta = 100 * ((after - before) / before) if before else None
        report[key]["change_pct"] = delta if delta is not None and math.isfinite(delta) else None
    return report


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=21)
    parser.add_argument("--baseline", type=Path, help="Trusted earlier route.py to execute on the same checkout")
    parser.add_argument("--base", default="HEAD", help="Git revision for both planners")
    parser.add_argument("--observations", type=Path, help="Summarize paired completed tasks instead of timing commands")
    parser.add_argument("--max-regression-pct", type=float, metavar="N",
                        help="Fail on paired increases above N percent or slower batched role lookup.")
    args = parser.parse_args()
    limit = args.max_regression_pct
    if limit is not None and (not math.isfinite(limit) or limit < 0):
        parser.error("--max-regression-pct must be finite and nonnegative")
    if args.runs < 1:
        parser.error("--runs must be positive")
    try:
        if args.observations:
            rows = args.observations.read_text(encoding="utf-8").splitlines()
            report = paired_results(json.loads(line) for line in rows if line.strip())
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
