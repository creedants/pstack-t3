"""Reconstruct evidence without running commands from an interrupted handoff."""

import json
import os
from pathlib import Path
import tempfile


def ci_action(failure, head, same):
    """Recommend one bounded action. The host must confirm it against live checks."""
    if not same or not isinstance(failure, dict) or failure.get("head") != head:
        return "refresh"
    if failure.get("cause") == "code":
        return "reproduce"
    attempt = failure.get("attempt")
    if failure.get("cause") == "infrastructure" and type(attempt) is int and attempt == 1:
        return "retry-failed-job-once"
    return "investigate"


def provider_action(failure, head, same):
    """Route failed work through the existing runtime without selecting a provider."""
    if not same or not isinstance(failure, dict) or failure.get("head") != head:
        return "refresh"
    attempt = failure.get("attempt")
    if type(attempt) is not int or attempt != 1:
        return "investigate"
    if failure.get("cause") == "usage-limit":
        return "check-configured-backups"
    if failure.get("cause") == "interrupted":
        return "confirm-stopped-before-retry"
    return "investigate"


def incidents(record):
    entries = record.get("incidents", {})
    if not isinstance(entries, dict) or any(key not in ("provider", "ci") or not isinstance(value, str)
                                            for key, value in entries.items()):
        raise ValueError("expected incident resolution text by provider or ci")
    return dict(entries)


def recovery(result, record, template, git, revision):
    """Rebuild an interrupted handoff. Discard stale proof and always refresh CI."""
    fresh = template(result)
    same = all(fresh[key] == record.get(key) for key in ("head", "base", "route", "scope", "risk", "delivery"))
    same = same and not git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none")
    same = same and revision("HEAD") == fresh["head"]
    failed = record.get("providerFailure")
    interrupted = failed.get("check") if isinstance(failed, dict) else None
    if "providerFailure" in record and (not isinstance(interrupted, str)
                                        or interrupted not in fresh["checks"] or failed.get("head") != fresh["head"]):
        same = False
    ci = record.get("ciFailure")
    if "ciFailure" in record and (not isinstance(ci, dict) or ci.get("head") != fresh["head"]
                                  or result["delivery"] == "local"):
        same = False
    # A code failure contradicts the local acceptance results. Never carry
    # an integrated completion claim across an interrupted review.
    excluded = {"ci", "review", "completion"}
    if isinstance(interrupted, str):
        excluded.add(interrupted)
    if isinstance(ci, dict) and ci.get("cause") == "code":
        excluded.update(("behavior", "build", "tests"))
    if same:
        for name in fresh["checks"]:
            prior = record["checks"].get(name)
            if (name not in excluded and isinstance(prior, dict) and prior.get("passed") is True
                    and isinstance(prior.get("evidence"), str) and prior["evidence"].strip()):
                fresh["checks"][name] = {"passed": True, "evidence": prior["evidence"]}
    prior_incidents = incidents(record)
    carried = {name: evidence if same else "" for name, evidence in prior_incidents.items()}
    for name in ("provider", "ci"):
        if name + "Failure" in record:
            carried[name] = ""
    if carried:
        fresh["incidents"] = carried
    pending = [key for key, check in fresh["checks"].items() if not check["passed"]]
    recovered = {"handoff": fresh, "pending": pending, "next": pending[0] if pending else "verify"}
    if "providerFailure" in record:
        recovered["providerAction"] = provider_action(failed, fresh["head"], same)
    if "ciFailure" in record and result["delivery"] != "local":
        recovered["ciAction"] = ci_action(record["ciFailure"], fresh["head"], same)
    if carried:
        unresolved = [name for name, evidence in carried.items() if not evidence.strip()]
        recovered["unresolved"] = unresolved
        if unresolved:
            recovered["next"] = "resolve-incidents"
        # Concurrent failures need one diagnosis before any external action.
        if len(unresolved) > 1:
            for name in unresolved:
                if name + "Action" in recovered:
                    recovered[name + "Action"] = "investigate" if same else "refresh"
        # A second interruption must not reissue an outstanding retry.
        for name in unresolved:
            if same and name in prior_incidents and not prior_incidents[name].strip() and name + "Action" in recovered:
                recovered[name + "Action"] = "investigate"
    if not same:
        recovered["next"] = "refresh"
    return recovered


def save_handoff(path, record, git):
    """Publish a complete private record without overwriting an earlier one."""
    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
    directory = path.parent.resolve(strict=True)
    if directory.is_relative_to(root):
        raise ValueError("--recover-to must be outside the checkout")
    with tempfile.NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8") as output:
        json.dump(record, output, indent=2, sort_keys=True)
        output.flush()
        os.fsync(output.fileno())
        os.link(output.name, directory / path.name)
