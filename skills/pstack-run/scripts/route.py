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


def inspect_changes(base, changed=None):
    """Include both sides of renames, staged and unstaged changes, and new files."""
    # With -z, each record has a fixed number of metadata fields followed
    # by a raw path. Disable rename folding so both paths stay visible.
    status = git("--no-optional-locks", "status", "--porcelain=v2", "-z", "--branch",
                 "--no-ahead-behind", "--no-renames", "--untracked-files=all", "--ignore-submodules=none")
    head = None
    paths = set()
    for record in status.split(b"\0"):
        if record.startswith(b"# branch.oid "):
            head = record.removeprefix(b"# branch.oid ").decode("ascii")
        elif record.startswith(b"u "):
            raise ValueError("resolve unmerged paths before planning")
        elif record and not record.startswith(b"# "):
            fields = {b"1": 8, b"?": 1}.get(record[:1])
            if not fields or record.count(b" ") < fields:
                raise ValueError("unexpected Git status record")
            paths.add(record.split(b" ", fields)[-1])
    if not head or head == "(initial)":
        raise ValueError("Git inspection requires a committed HEAD")
    target = head if base in ("HEAD", head) else revision(base)
    start = head
    if target != head:
        start = git("merge-base", target, head).decode("ascii").strip()
        if start != head:
            committed = git("diff", "--no-ext-diff", "--no-relative", "--ignore-submodules=none",
                            "--no-renames", "--name-only", "-z", start, head, "--")
            paths.update(committed.split(b"\0")[:-1])
    paths = {name.decode("utf-8", "surrogateescape") for name in paths}
    if changed is not None:
        changed.update(paths)
    return {"head": head, "base": start, "files": len(paths),
            "sensitive": sorted(path for path in paths if BOUNDARY.search(path))}


def infer_scope(paths):
    """Tests and documentation can accompany a single implementation area."""
    areas = set()
    for path in paths:
        parts = path.split("/")
        if parts[0] in {"tests", "test", "docs", "changes"}:
            continue
        if parts[0] in {"src", "lib", "packages", "apps", "services", "skills"}:
            areas.add(tuple(parts[:2]) if len(parts) > 2 else (parts[0],))
        else:
            areas.add((parts[0],) if len(parts) > 1 else ())
    return "cross-cutting" if len(areas) > 1 else "bounded"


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


def check_evidence(plan, data):
    """Check the structure and freshness of reported evidence. Never execute it."""
    if not plan["changes"]:
        raise ValueError("--verify requires --base")
    if not isinstance(data, dict) or not isinstance(data.get("checks"), dict):
        raise ValueError("expected an object with a checks object")
    issues = plan["missing"]
    if "providerFailure" in data or "ciFailure" in data:
        issues.append("unresolved failure record, resume and verify a fresh handoff")
    if "incidents" in data:
        from recover import incidents
        for source, resolution in incidents(data).items():
            if not resolution.strip():
                issues.append(f"unresolved {source} incident")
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


def resume(args, record, sensitive):
    """A previous run can raise requirements, never authorize work."""
    if not isinstance(record, dict) or not isinstance(record.get("checks"), dict):
        raise ValueError("expected an object with a checks object")
    if record.get("delivery") != args.delivery:
        raise ValueError("resume requires the same explicit delivery limit")
    for name, levels in (("scope", ("bounded", "cross-cutting", "program")),
                         ("risk", ("routine", "unknown", "high"))):
        previous = record.get(name)
        if previous not in levels:
            raise ValueError(f"invalid prior {name}")
        if levels.index(previous) > levels.index(getattr(args, name)):
            setattr(args, name, previous)
    if not isinstance(record.get("route"), str) or record["route"] not in ROUTES:
        raise ValueError("invalid prior route")
    checks = record["checks"]
    if "rollback" in checks and not sensitive:
        args.risk = "high"
    if "specialist" in checks:
        args.specialist = True
    if record["route"] == "autonomous" or "completion" in checks:
        args.scope = "program"
    elif record["route"] == "collaborative" or "review" in checks:
        if args.prefer == "direct":
            raise ValueError("resume cannot drop review")
        if args.prefer == "auto" and args.scope != "program":
            args.prefer = "collaborative"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--scope", default="auto", choices=("auto", "bounded", "cross-cutting", "program"),
                        help="Infer scope from Git paths or declare a bounded task, coupled work or a program.")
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
    parser.add_argument("--local-check", metavar="SHA",
                        help="Check a routine local diff against its saved full head. Use alone.")
    parser.add_argument("--base", help="Inspect changes from the merge base with this Git revision.")
    parser.add_argument("--adaptive", action="store_true", help="Suggest effort and roles for pending work.")
    parser.add_argument("--history", type=Path, help="Paired effort observations for --adaptive and --parent.")
    parser.add_argument("--task-class", help="Match only this class of historical tasks.")
    parser.add_argument("--catalog", type=Path, help="Resolve suggested roles from a live catalog with --adaptive.")
    parser.add_argument("--parent", help="Current provider/model for --catalog or --history.")
    parser.add_argument("--runtime-mode", help="Host runtime mode for --catalog.")
    parser.add_argument("--brief", action="store_true", help="Shorten successful direct plans only.")
    parser.add_argument("--focus", action="store_true", help="Suggest Python tests before the required suite.")
    parser.add_argument("--cache-dir", type=Path, help="Reuse a private dependency index outside the checkout with --focus.")
    parser.add_argument("--recover-to", type=Path, metavar="FILE",
                        help="With --resume, save a fresh private handoff outside the checkout without overwriting.")
    handoff = parser.add_mutually_exclusive_group()
    handoff.add_argument("--resume", type=Path, metavar="FILE",
                         help="Recover pending checks from a private handoff without granting permission.")
    handoff.add_argument("--template", action="store_true", help="Print a blank handoff record for this plan.")
    handoff.add_argument("--verify", type=Path, metavar="FILE",
                         help="Check evidence for a committed change. Store the JSON outside the worktree.")
    args = parser.parse_args(argv)
    if args.local_check is not None:
        raw = sys.argv[1:] if argv is None else list(argv)
        if raw not in (["--local-check", args.local_check], ["--local-check=" + args.local_check]):
            parser.error("--local-check must be used alone")
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.local_check):
            parser.error("--local-check needs a saved full Git commit ID")
        args.base, args.risk, args.brief = args.local_check, "routine", True
    args.available = args.available or []
    try:
        if args.recover_to and not args.resume:
            parser.error("--recover-to requires --resume")
        if args.adaptive and (args.verify or args.template):
            parser.error("--adaptive is for planning and recovery")
        if args.history or args.task_class is not None:
            if not (args.adaptive and args.history and args.task_class and args.parent
                    and re.fullmatch(r"[^:\s]+", args.task_class)
                    and re.fullmatch(r"[^/:\s]+/[^:\s]+", args.parent)):
                parser.error("history requires --adaptive, --history, --parent provider/model and --task-class")
        if args.catalog or args.runtime_mode or (args.parent and not args.history):
            if not (args.adaptive and args.catalog and args.parent):
                parser.error("role resolution requires --adaptive, --catalog and --parent")
        if args.focus and (args.template or args.verify):
            parser.error("--focus is for planning and recovery")
        if args.cache_dir and not args.focus:
            parser.error("--cache-dir requires --focus")
        if (args.focus or args.resume) and not args.base:
            parser.error("--focus and --resume require --base")
        paths = set()
        changes = inspect_changes(args.base, paths) if args.base is not None else None
        automatic = args.scope == "auto"
        if automatic:
            args.scope = infer_scope(paths)
        if args.resume or args.verify:
            record = json.loads((args.resume or args.verify).read_text(encoding="utf-8"))
        if args.resume:
            resume(args, record, changes["sensitive"])
        result = plan(args, changes)
        if args.local_check:
            if changes["base"] != args.local_check or changes["head"] != args.local_check:
                result["missing"].append("head changed, replan against the original base")
            if not result["missing"]:
                from local_check import check_diff
                result["missing"].extend(check_diff(git, changes["head"]))
        if automatic or args.resume:
            result["delegate"] = [name for name in result["required"] if name in ("review", "specialist")]
        if args.focus:
            from impact import suggest
            result["focus"] = suggest(git, paths, args.cache_dir)
        if args.resume and not result["missing"]:
            from recover import recovery, save_handoff
            result["recovery"] = recovery(result, record, template, git, revision)
        if args.adaptive:
            from strategy import resolve_roles, strategy
            advice = strategy(result)
            if args.history:
                from observations import calibrate
                calibrate(advice, args.history, args.parent, args.task_class)
            result["strategy"] = advice
            paused = result.get("recovery", {}).get("next") in ("refresh", "resolve-incidents")
            result["delegate"] = [] if paused or result["missing"] else list(advice["roles"])
            if result["delegate"] and args.catalog:
                advice["resolution"] = resolve_roles(advice["roles"], args.catalog, args.parent, args.runtime_mode)
        if args.recover_to and not result["missing"]:
            save_handoff(args.recover_to, result["recovery"]["handoff"], git)
        if args.template and not result["changes"]:
            parser.error("--template requires --base")
        if args.verify:
            check_evidence(result, record)
    except (ValueError, OSError, RecursionError, OverflowError) as error:
        parser.error(str(error))
    result["status"] = "blocked" if result["missing"] else ("complete" if args.verify else "planned")
    if (args.brief and result["route"] == "direct" and result["status"] == "planned"
            and not (args.template or args.focus or args.resume)):
        result = {key: result[key] for key in ("route", "status", "checks", "instructions", "missing")}
        if args.adaptive:
            result["strategy"] = advice
        if changes:
            result.update(head=changes["head"], files=changes["files"])
    if args.template and not result["missing"]:
        print(json.dumps(template(result), indent=2, sort_keys=True))
    else:
        print(json.dumps(result, sort_keys=True), file=sys.stderr if args.template else sys.stdout)
    return int(bool(result["missing"]))


if __name__ == "__main__":
    sys.exit(main())
