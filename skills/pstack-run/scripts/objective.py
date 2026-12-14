"""Checkpoint a local objective and verify its committed result. Never publish."""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


def validate(plan):
    if not isinstance(plan, dict) or set(plan) != {"goal", "attempts", "timeout", "checks"}:
        raise ValueError("expected goal, attempts, timeout and checks")
    if not isinstance(plan["goal"], str) or not plan["goal"].strip():
        raise ValueError("expected a nonempty goal")
    for key in ("attempts", "timeout"):
        if type(plan[key]) is not int or not 1 <= plan[key] <= 1_000_000:
            raise ValueError(f"invalid {key}")
    checks = plan["checks"]
    if not isinstance(checks, dict) or not checks or len(checks) > plan["attempts"]:
        raise ValueError("budget must cover every check")
    for name, spec in checks.items():
        if (not re.fullmatch(r"[a-zA-Z0-9_-]+", name) or not isinstance(spec, dict)
                or set(spec) - {"argv", "after", "parallel", "oracle", "sha256"}
                or type(spec.get("parallel", False)) is not bool):
            raise ValueError("invalid check definition")
        argv, after = spec.get("argv"), spec.get("after", [])
        if "oracle" in spec or "sha256" in spec:
            if ("argv" in spec or not isinstance(spec.get("oracle"), str) or not Path(spec["oracle"]).is_absolute()
                    or not isinstance(spec.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", spec["sha256"])):
                raise ValueError(f"invalid independent check {name}")
            from check_batch import command
            command(spec)
            argv = ["oracle"]
        if (not isinstance(argv, list) or not argv or not all(isinstance(x, str) and "\0" not in x for x in argv)
                or not argv[0] or not isinstance(after, list) or not all(isinstance(x, str) and x in checks for x in after)):
            raise ValueError(f"invalid command or dependency for {name}")
    done = set()
    while len(done) < len(checks):
        ready = [k for k, spec in checks.items() if k not in done and done.issuperset(spec.get("after", []))]
        if not ready:
            raise ValueError("dependency cycle")
        done.update(ready)
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


@contextlib.contextmanager
def directory_lock(directory):
    import fcntl

    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("another objective operation is active") from error
        yield fd
    finally:
        os.close(fd)


@contextlib.contextmanager
def locked(directory, root, create, action):
    if directory.is_relative_to(root):
        raise ValueError("choose a private directory outside the checkout")
    with contextlib.ExitStack() as locks:
        descriptors = []
        # One order across all stores. Keep both locks alive in check processes.
        if action in ("check", "run", "verify", "receipt"):
            descriptors.append(locks.enter_context(directory_lock(root)))
        if create:
            directory.mkdir(mode=0o700)
        info = directory.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("objective directory must be private and owned by you")
        if action != "status":
            descriptors.append(locks.enter_context(directory_lock(directory)))
        yield tuple(descriptors)


def save(path, state):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as output:
        try:
            json.dump(state, output)
            output.flush()
            os.fsync(output.fileno())
            output.close()
            os.replace(output.name, path)
        finally:
            Path(output.name).unlink(missing_ok=True)


def snapshot(base):
    from route import git, revision

    head = revision("HEAD")
    git("merge-base", "--is-ancestor", base, head)
    if git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"):
        raise ValueError("commit or set aside changes before verifying the objective")
    return head


def pending(state, head):
    checks = state["checks"]
    passed = {name for name, item in state["results"].items()
              if item["head"] == head and item["status"] == "passed"}
    ready = [k for k, after in checks.items() if k not in passed and passed.issuperset(after)]
    # Favor checks that recently caught problems, then start long checks early.
    recent = {}
    for event in state.get("history", []):
        if event["event"] == "finished" and event["status"] in ("passed", "failed"):
            samples = recent.setdefault(event["check"], [])
            samples.append(event["status"] == "failed")

    def priority(name):
        samples = recent.get(name, [])[-8:]
        score = sum(samples) / len(samples) if samples else int(bool(state["failures"].get(name)))
        return -score, -state["results"].get(name, {}).get("seconds", 0)

    ready.sort(key=priority)
    return ready, [k for k in checks if k not in passed]


def record(state, head, event, **fields):
    # Keep a bounded audit trail without commands, output or conversation text.
    history = state.setdefault("history", [])
    history.append(dict(at=time.time_ns(), head=head, event=event, **fields))
    del history[:-100]


def receipt(state, head):
    _, todo = pending(state, head)
    checks = {name: item["status"] for name, item in state["results"].items()
              if item["head"] == head and name in state["checks"]}
    passed = not todo and not state["active"]
    print(json.dumps(dict(head=head, base=state["base"], digest=state["digest"],
                          checks=checks, pending=todo, remaining=state["remaining"], passed=passed)))
    return int(not passed)


def run(path, state, args, head, fds, plan):
    from check_batch import batch, command, select

    if state["active"] and not args.confirm_stopped:
        raise ValueError("confirm the interrupted check has stopped before retrying")
    if args.fresh:
        state["results"].clear()
        record(state, head, "invalidated")
        save(path, state)
    while state["remaining"]:
        ready, _ = pending(state, head)
        if not ready:
            if state["active"]:
                state["active"] = None
                save(path, state)
            break
        if snapshot(state["base"]) != head:
            raise ValueError("checkout changed before starting check")
        names = select(ready, plan["checks"], min(args.jobs, state["remaining"]))
        commands = {k: command(plan["checks"][k]) for k in names}
        state["active"] = names if len(names) > 1 else names[0]
        state["remaining"] -= len(names)
        record(state, head, "started", checks=names, remaining=state["remaining"])
        save(path, state)
        results = {}
        changed = False
        for name, result in batch(commands, plan["timeout"], fds):
            results[name] = result
            try:
                changed = changed or snapshot(state["base"]) != head
            except ValueError:
                changed = True
            if len(results) < len(names):
                # Keep the batch provisional until its last peer exits.
                remaining = [k for k in names if k not in results]
                state["active"] = remaining if len(remaining) > 1 else remaining[0]
                for key, item in results.items():
                    status = "changed" if changed else item["status"]
                    state["results"][key] = dict(item, head=head, status=status)
                save(path, state)
        for name, result in results.items():
            if changed:
                result["status"] = "changed"
            record(state, head, "finished", check=name, **result)
            state["results"][name] = dict(result, head=head)
            if result["status"] != "passed":
                state["failures"][name] = state["failures"].get(name, 0) + 1
        state["active"] = None
        save(path, state)
        if any(result["status"] != "passed" for result in results.values()):
            break


def verify(state, args, head):
    from route import git

    if state.get("local_only"):
        raise ValueError("local checks cannot close a program; use init before implementation")
    if state["active"] or pending(state, head)[1] or head == state["base"]:
        raise ValueError("finish checks on a changed commit before verification")
    evidence = args.handoff.resolve(strict=True)
    if evidence.is_relative_to(Path.cwd()):
        raise ValueError("keep the handoff outside the checkout")
    command = [sys.executable, str(Path(__file__).with_name("route.py")), "--scope", "program",
               "--allow-program", "--risk", state["risk"], "--base", state["base"]]
    record = read(evidence)
    if not isinstance(record, dict) or record.get("objective") != state["digest"]:
        raise ValueError("handoff must identify this objective digest")
    for capability in args.available:
        command.extend(["--available", capability])
    # Check the same bytes we bound to the objective even if the original is replaced.
    with tempfile.NamedTemporaryFile(mode="w", dir=args.store) as proof:
        json.dump(record, proof)
        proof.flush()
        result = subprocess.run([*command, "--verify", proof.name], capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise ValueError(result.stderr.strip() or str(json.loads(result.stdout)["missing"]))
    if json.loads(result.stdout)["changes"]["head"] != head or snapshot(state["base"]) != head:
        raise ValueError("HEAD moved during verification")
    git("diff", "--check", state["base"], head, "--")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, type=Path, help="Private objective directory outside Git.")
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init", help="Register a reviewed plan at a clean starting commit.")
    init.add_argument("plan", type=Path)
    init.add_argument("--risk", choices=("unknown", "high"), default="unknown")
    status = commands.add_parser("status", help="Show pending checks and current decisions without executing a plan.")
    status.add_argument("--brief", action="store_true", help="Return only the goal and next action for a handoff.")
    start = commands.add_parser("run", help="Execute pending checks from this explicitly supplied, trusted plan.")
    check = commands.add_parser("check", help="Start or resume local checks and print a commit receipt.")
    proof = commands.add_parser("receipt", help="Read results for the current commit and plan without executing checks.")
    proof.add_argument("plan", type=Path)
    for action in (start, check):
        action.add_argument("plan", type=Path)
        action.add_argument("--jobs", type=int, default=1, help="Maximum simultaneous independent checks, 1 to 8.")
        action.add_argument("--confirm-stopped", action="store_true", help="The previous interrupted check has stopped.")
        action.add_argument("--fresh", action="store_true", help="Discard cached outcomes without resetting the budget.")
    note = commands.add_parser("note", help="Remember a decision while its tracked file stays unchanged.")
    note.add_argument("file")
    note.add_argument("decision")
    finish = commands.add_parser("verify", help="Require a fresh local program handoff and independent review.")
    finish.add_argument("handoff", type=Path)
    start.add_argument("--handoff", type=Path, help="Verify this independent record after all checks pass.")
    for action in (start, finish):
        action.add_argument("--available", choices=("review", "threads", "worktrees", "watch"),
                            action="append", default=[], help="Repeat for each confirmed program capability.")
    args = parser.parse_args(argv)
    if args.action in ("check", "run") and not 1 <= args.jobs <= 8:
        parser.error("--jobs must be between 1 and 8")
    from route import git, revision

    try:
        root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
        if root != Path.cwd():
            raise ValueError("run at the checkout root")
        directory = args.store.resolve()
        path = directory / "objective.json"
        create = args.action == "init" or (args.action == "check" and not directory.exists())
        if hasattr(args, "plan"):
            plan = read(args.plan)
            digest = validate(plan)
            dependencies = {k: v.get("after", []) for k, v in plan["checks"].items()}
        if create:
            base = snapshot(revision("HEAD"))
        with locked(directory, root, create, args.action) as fds:
            if create:
                state = dict(version=1, root=str(root), base=base, goal=plan["goal"],
                             risk=getattr(args, "risk", "unknown"), local_only=args.action == "check",
                             checks=dependencies,
                             remaining=plan["attempts"], digest=digest, active=None, failures={}, results={}, notes={})
                save(path, state)
            else:
                state = read(path)
            if state["version"] != 1 or state["root"] != str(root):
                raise ValueError("objective belongs to another version or checkout")
            if hasattr(args, "plan") and (digest != state["digest"] or dependencies != state["checks"]):
                raise ValueError("plan changed since initialization")
            head = revision("HEAD") if args.action == "status" else snapshot(state["base"])
            if args.action == "note":
                if (not args.decision.strip() or git("ls-files", "-z", "--", ":(literal)" + args.file)
                        != os.fsencode(args.file) + b"\0"):
                    raise ValueError("supply a tracked path and a decision")
                state["notes"][args.file] = dict(head=head, decision=args.decision)
                save(path, state)
            elif args.action in ("run", "check"):
                run(path, state, args, head, fds, plan)
            if args.action in ("check", "receipt"):
                if snapshot(state["base"]) != head:
                    raise ValueError("checkout changed before receipt")
                return receipt(state, head)
            verified = args.action == "verify" or (
                args.action == "run" and args.handoff is not None and not pending(state, head)[1])
            if verified:
                # Supersede prior success before starting a fallible or interrupted recheck.
                record(state, head, "verifying")
                save(path, state)
                try:
                    verify(state, args, head)
                    if snapshot(state["base"]) != head:
                        raise ValueError("checkout changed during verification")
                except Exception:
                    record(state, head, "verification-failed")
                    save(path, state)
                    raise
                record(state, head, "verified")
                save(path, state)
                dirty = False
            else:
                head = revision("HEAD")
                dirty = bool(git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"))
            ready, todo = pending(state, head)
            if dirty:
                ready, todo = [], list(state["checks"])
            if args.action == "status" and args.brief:
                if dirty:
                    action = "inspect-worktree"
                elif state["active"]:
                    action = "confirm-stopped"
                elif state.get("local_only"):
                    action = "checks-passed" if not todo else "check" if state["remaining"] else "budget-exhausted"
                elif head == state["base"]:
                    action = "implement"
                elif not todo:
                    last = state.get("history", [])[-1:]
                    action = "verified" if last and last[0]["event"] == "verified" and last[0]["head"] == head else "verify"
                else:
                    action = "run" if state["remaining"] else "budget-exhausted"
                print(json.dumps(dict(goal=state["goal"], head=head, remaining=state["remaining"],
                                      active=state["active"], next=action, ready=ready if action in ("run", "check") else [])))
                return 0
            notes = {name: data["decision"] for name, data in state["notes"].items()
                     if not git("diff", "--name-only", data["head"], head, "--", ":(literal)" + name)}
            if args.action != "status":
                state.pop("history", None)
            print(json.dumps(dict(state, notes={} if dirty else notes, head=head, dirty=dirty,
                                  ready=ready if state["remaining"] and not state["active"] else [], pending=todo,
                                  verified=verified)))
            return int(args.action == "run" and bool(todo))
    except (ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
