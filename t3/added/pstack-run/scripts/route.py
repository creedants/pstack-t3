#!/usr/bin/env python3
"""Choose a workflow and check a handoff against the current Git revision."""

import argparse
import json
from pathlib import Path
import re
import sys


ROUTES = {
    "direct": (),
    "collaborative": ("review",),
    "autonomous": ("review", "threads", "worktrees", "watch"),
}
# A path can raise the review floor. Absence of a match never establishes low risk.
BOUNDARY = re.compile(
    r"(?:^|/)(?:\.github/workflows/|\.gitlab-ci\.yml$|CODEOWNERS$|"
    r"(?:auth|authentication|authorization|permissions?|payments?|billing|"
    r"migrations?|secrets?|deploy|release|security)(?:[./_-]|$))", re.I
)


def git(*args):
    import subprocess

    try:
        result = subprocess.run(["git", *args], capture_output=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        raise ValueError("Git inspection timed out") from error
    if result.returncode:
        raise ValueError(f"git {args[0]} failed. Check the checkout and base revision.")
    return result.stdout


def revision(ref):
    return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode("ascii").strip()


def inspect_changes(base):
    """Include both sides of renames, staged and unstaged changes, and new files."""
    head = revision("HEAD")
    target = head if base == "HEAD" else revision(base)
    start = head
    paths = set()
    if target != head:
        start = git("merge-base", target, head).decode("ascii").strip()
        if start != head:
            committed = git("diff", "--no-ext-diff", "--no-relative", "--ignore-submodules=none",
                            "--no-renames", "--name-only", "-z", start, head, "--")
            paths.update(committed.split(b"\0")[:-1])
    # Porcelain v1 keeps both index and worktree status, even for a staged
    # change reversed on disk. Disable rename folding to retain both paths.
    status = git("--no-optional-locks", "status", "--porcelain=v1", "-z", "--no-renames",
                 "--untracked-files=all", "--ignore-submodules=none")
    paths.update(record[3:] for record in status.split(b"\0") if record)
    paths = {name.decode("utf-8", "surrogateescape") for name in paths}
    return {"head": head, "base": start, "files": len(paths),
            "sensitive": sorted(path for path in paths if BOUNDARY.search(path))}


def plan(args, changes):
    reasons = []
    if args.scope != "bounded":
        reasons.append(args.scope)
    if args.risk != "routine":
        reasons.append(f"{args.risk} risk")
    if changes and changes["sensitive"]:
        reasons.append("sensitive paths")
    if args.specialist:
        reasons.append("specialist requested")
    if args.delivery != "local":
        reasons.append(f"{args.delivery} requested")

    route = "direct"
    if args.scope == "program" or args.prefer == "autonomous":
        route = "autonomous"
    elif reasons or args.prefer == "collaborative":
        route = "collaborative"

    blockers = []
    if args.prefer not in ("auto", route):
        blockers.append(f"{args.prefer} conflicts with required {route} work")
    if route == "autonomous" and args.scope != "program":
        blockers.append("define a program with a completion condition")
    if route == "autonomous" and not args.allow_program:
        blockers.append("program authorization")
    required = list(ROUTES[route])
    if args.specialist:
        required.append("specialist")
    if args.delivery != "local":
        if not changes:
            blockers.append("Git base")
        if "watch" not in required:
            required.append("watch")
    blockers.extend(f"missing {name}" for name in required if name not in args.available)
    checks = ["behavior", "tests", "build", "diff"]
    if route != "direct":
        checks.append("review")
    if args.specialist:
        checks.append("specialist")
    if route == "autonomous":
        checks.append("completion")
    if args.risk == "high" or (changes and changes["sensitive"]):
        checks.append("rollback")
    if args.delivery == "merge":
        checks.append("ci")
    return {"route": route, "delivery": args.delivery, "scope": args.scope, "risk": args.risk,
            "reasons": reasons or ["explicit collaboration" if route != "direct" else "bounded routine work"],
            "required": required, "missing": blockers, "checks": checks,
            "instructions": f"{route}.md", "changes": changes}


def template(plan):
    record = {key: plan[key] for key in ("route", "delivery", "scope", "risk")}
    record.update(head=plan["changes"]["head"], base=plan["changes"]["base"])
    if "review" in plan["checks"]:
        record.update(author="", reviewer="")
    record["checks"] = {name: {"passed": False, "evidence": ""} for name in plan["checks"]}
    return record


def check_evidence(plan, path):
    """Check the structure and freshness of reported evidence. Never execute it."""
    if not plan["changes"]:
        raise ValueError("--verify requires --base")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("checks"), dict):
        raise ValueError("expected an object with a checks object")
    issues = plan["missing"]
    for field in ("head", "base"):
        if data.get(field) != plan["changes"][field]:
            issues.append(f"stale or missing {field}")
    if not plan["changes"]["files"] and plan["delivery"] != "local":
        issues.append("no changes to publish")
    for field in ("route", "delivery", "risk", "scope"):
        if data.get(field) != plan[field]:
            issues.append(f"wrong or missing {field}")
    for name in plan["checks"]:
        record = data["checks"].get(name)
        if not isinstance(record, dict) or record.get("passed") is not True:
            issues.append(f"{name} did not pass")
        elif not isinstance(record.get("evidence"), str) or not record["evidence"].strip():
            issues.append(f"{name} lacks evidence")
    if "review" in plan["checks"]:
        author, reviewer = data.get("author"), data.get("reviewer")
        if (not all(isinstance(label, str) and label.strip() for label in (author, reviewer))
                or author.strip() == reviewer.strip()):
            issues.append("distinct author and reviewer identities required")
    if git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"):
        issues.append("working tree has uncommitted changes")
    if revision("HEAD") != plan["changes"]["head"]:
        issues.append("head moved during verification")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--scope", required=True, choices=("bounded", "cross-cutting", "program"),
                        help="One outcome, several coupled areas, or a long-running program.")
    parser.add_argument("--risk", choices=("routine", "unknown", "high"), default="unknown",
                        help="Use routine only after inspecting the affected behavior.")
    parser.add_argument("--delivery", choices=("local", "pr", "merge"), default="local",
                        help="Requested stopping point. This command never publishes or merges.")
    parser.add_argument("--prefer", choices=("auto", *ROUTES), default="auto",
                        help="Explicit user preference. Conflicts block the plan.")
    parser.add_argument("--available", action="append", choices=("review", "specialist", "threads", "worktrees", "watch"),
                        help="Confirmed and permitted capability. Repeat for each one.")
    parser.add_argument("--specialist", action="store_true", help="Require a separate specialist result.")
    parser.add_argument("--allow-program", action="store_true", help="The user authorized autonomous coordination.")
    parser.add_argument("--base", help="Inspect changes from the merge base with this Git revision.")
    handoff = parser.add_mutually_exclusive_group()
    handoff.add_argument("--template", action="store_true", help="Print a blank handoff record for this plan.")
    handoff.add_argument("--verify", type=Path, metavar="FILE",
                         help="Check evidence for a committed change. Store the JSON outside the worktree.")
    args = parser.parse_args(argv)
    args.available = args.available or []
    try:
        result = plan(args, inspect_changes(args.base) if args.base is not None else None)
        if args.template and not result["changes"]:
            parser.error("--template requires --base")
        if args.verify:
            check_evidence(result, args.verify)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    result["status"] = "blocked" if result["missing"] else ("complete" if args.verify else "planned")
    if args.template and not result["missing"]:
        print(json.dumps(template(result), indent=2, sort_keys=True))
    else:
        print(json.dumps(result, sort_keys=True), file=sys.stderr if args.template else sys.stdout)
    return int(bool(result["missing"]))


if __name__ == "__main__":
    sys.exit(main())
