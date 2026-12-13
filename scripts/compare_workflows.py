"""Compare matched Astra runs. Missing billing stays unknown for the whole arm."""

import argparse
import json
import math
from pathlib import Path
from statistics import mean


ARMS = ("A", "B", "C", "D")
COUNTS = ("tokens", "cached", "output", "checks", "defects", "mutants", "missed", "interventions")


def compare(rows):
    tasks = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("task"), str) or not row["task"].strip():
            raise ValueError("expected a named task")
        task, arm = row["task"], row.get("arm")
        group = tasks.setdefault(task, {})
        if arm not in ARMS or arm in group:
            raise ValueError(f"{task} needs one observation per arm")
        if any(type(row.get(k)) is not int or row[k] < 0 for k in COUNTS):
            raise ValueError(f"{task} needs nonnegative integer counts")
        if (row["cached"] + row["output"] > row["tokens"] or not row["checks"] or not row["mutants"]
                or row["defects"] > row["checks"] or row["missed"] > row["mutants"]):
            raise ValueError(f"inconsistent counts for {task}")
        for key in ("seconds", "cost_usd"):
            value = row.get(key)
            if key == "cost_usd" and value is None:
                continue
            if type(value) not in (int, float) or value < 0 or not math.isfinite(value):
                raise ValueError(f"invalid {key}")
        group[arm] = row
    if not tasks:
        raise ValueError("empty comparison")
    for task, group in tasks.items():
        if len(group) != len(ARMS) or len({(r["checks"], r["mutants"]) for r in group.values()}) != 1:
            raise ValueError(f"unmatched tasks or checks for {task}")
    result = {}
    for arm in ARMS:
        samples = [g[arm] for g in tasks.values()]
        costs = [r.get("cost_usd") for r in samples]
        result[arm] = {
            "tasks": len(samples),
            "solved": sum(r["defects"] == 0 for r in samples),
            "mean_seconds": mean(r["seconds"] for r in samples),
            "mean_tokens": mean(r["tokens"] for r in samples),
            "mean_uncached_plus_output": mean(r["tokens"] - r["cached"] for r in samples),
            "mean_cost_usd": None if None in costs else mean(costs),
            "faster_than_A": sum(g[arm]["seconds"] < g["A"]["seconds"] for g in tasks.values()),
            **{k: sum(r[k] for r in samples) for k in ("checks", "defects", "mutants", "missed", "interventions")},
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        with args.observations.open(encoding="utf-8") as stream:
            print(json.dumps(compare(json.loads(line) for line in stream if line.strip()), indent=2, allow_nan=False))
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))
