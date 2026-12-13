"""Shared paired measurements and conservative, model-specific effort advice."""

import json
import math
import statistics

METRICS = ("tokens", "seconds", "launches", "cost_usd", "defects", "interventions")


def paired_results(rows, *, strict_quality=False):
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
        if strict_quality and key in ("defects", "interventions"):
            if len(matched) != len(pairs):
                raise ValueError(f"strict quality requires complete {key} observations")
            for pair in matched:
                if pair["candidate"][key] > pair["baseline"][key]:
                    raise ValueError(f"{key} increased on {pair['candidate']['task']}")
        improved = sum(p["candidate"][key] < p["baseline"][key] for p in matched)
        regressed = sum(p["candidate"][key] > p["baseline"][key] for p in matched)
        report[key] = {"pairs": len(matched), "improved": improved, "regressed": regressed,
                       "unchanged": len(matched) - improved - regressed}
        for arm in ("baseline", "candidate"):
            report[key][arm] = statistics.mean(p[arm][key] for p in matched) if matched else None
        before, after = report[key]["baseline"], report[key]["candidate"]
        # Divide before scaling to avoid overflowing when both means are large.
        delta = 100 * ((after - before) / before) if before else None
        report[key]["change_pct"] = delta if delta is not None and math.isfinite(delta) else None
    return report


def calibrate(advice, path, parent, task_class):
    """Compare low effort against medium within one explicitly named model and task class."""
    if advice["suggestedEffort"] != "low":
        advice["history"] = {"reason": "effort floor applies"}
        return
    prefix = f"{parent}:{task_class}:"
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("task"), str):
            raise ValueError("expected a named observation")
        if row["task"].startswith(prefix):
            if not row["task"][len(prefix):].strip():
                raise ValueError("missing trial identifier")
            rows.append(row)
    report = paired_results(rows) if rows else {}
    count = len(rows) // 2
    decision = {"pairs": count, "reason": "insufficient evidence"}
    advice["history"] = decision
    advice["suggestedEffort"] = "medium"
    for metric in ("defects", "interventions"):
        if count and report[metric]["regressed"]:
            decision["reason"] = f"{metric} regression"
            return
        if count and report[metric]["pairs"] != count:
            decision["reason"] = "incomplete quality data"
            return
    if count < 3:
        return
    if report["defects"]["candidate"] or report["interventions"]["candidate"]:
        decision["reason"] = "candidate required correction"
        return
    # Never infer dollars from token usage. Without billing require both proxies.
    metrics = ("cost_usd",) if report["cost_usd"]["pairs"] == count else ("seconds", "tokens")
    if any(report[key]["pairs"] != count for key in metrics):
        decision["reason"] = "incomplete efficiency data"
        return
    decision["metrics"] = list(metrics)
    if all(report[k]["candidate"] <= report[k]["baseline"] for k in metrics) and any(
            report[k]["candidate"] < report[k]["baseline"] for k in metrics):
        advice["suggestedEffort"] = "low"
        decision["reason"] = "matched improvement"
    else:
        decision["reason"] = "no consistent improvement"
