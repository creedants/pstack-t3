"""Checkpoint a local objective and verify its committed result. Never publish."""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import signal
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
                or set(spec) - {"argv", "after"}):
            raise ValueError("invalid check definition")
        argv, after = spec.get("argv"), spec.get("after", [])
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
def locked(directory, root, create, readonly):
    import fcntl

    if directory.is_relative_to(root):
        raise ValueError("choose a private directory outside the checkout")
    if create:
        directory.mkdir(mode=0o700)
    info = directory.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("objective directory must be private and owned by you")
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        if readonly:
            yield fd
            return
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("another objective operation is active") from error
        yield fd
    finally:
        os.close(fd)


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
    # A previously failing check gets the earliest eligible slot on a new revision.
    ready.sort(key=lambda k: -state["failures"].get(k, 0))
    return ready, [k for k in checks if k not in passed]


def execute(argv, timeout, fd):
    # Check logs belong to the caller. Keep stdout reserved for the JSON response.
    with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=sys.stderr, start_new_session=True,
                          pass_fds=(fd,)) as process:
        try:
            return "passed" if process.wait(timeout=timeout) == 0 else "failed"
        except BaseException as error:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            if isinstance(error, subprocess.TimeoutExpired):
                return "timeout"
            raise


def run(path, state, args, head, fd):
    plan = read(args.plan)
    if validate(plan) != state["digest"]:
        raise ValueError("plan changed since initialization")
    if state["active"] and not args.confirm_stopped:
        raise ValueError("confirm the interrupted check has stopped before retrying")
    while state["remaining"]:
        ready, _ = pending(state, head)
        if not ready:
            if state["active"]:
                state["active"] = None
                save(path, state)
            break
        if snapshot(state["base"]) != head:
            raise ValueError("checkout changed before starting check")
        name = ready[0]
        state["active"] = name
        state["remaining"] -= 1
        save(path, state)
        started = time.monotonic()
        try:
            status = execute(plan["checks"][name]["argv"], plan["timeout"], fd)
        except OSError as error:
            print(error, file=sys.stderr)
            status = "launch-failed"
        try:
            if snapshot(state["base"]) != head:
                status = "changed"
        except ValueError:
            status = "changed"
        state["results"][name] = dict(head=head, status=status, seconds=round(time.monotonic() - started, 3))
        state["active"] = None
        if status != "passed":
            state["failures"][name] = state["failures"].get(name, 0) + 1
        save(path, state)
        if status != "passed":
            break


def verify(state, args, head):
    from route import git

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
    commands.add_parser("status", help="Show pending checks and current decisions without executing a plan.")
    start = commands.add_parser("run", help="Execute pending checks from this explicitly supplied, trusted plan.")
    start.add_argument("plan", type=Path)
    start.add_argument("--confirm-stopped", action="store_true", help="The previous interrupted check has stopped.")
    note = commands.add_parser("note", help="Remember a decision while its tracked file stays unchanged.")
    note.add_argument("file")
    note.add_argument("decision")
    finish = commands.add_parser("verify", help="Require a fresh local program handoff and independent review.")
    finish.add_argument("handoff", type=Path)
    finish.add_argument("--available", choices=("review", "threads", "worktrees", "watch"), action="append", default=[],
                        help="Repeat for each confirmed program capability.")
    args = parser.parse_args(argv)
    from route import git, revision

    try:
        root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
        if root != Path.cwd():
            raise ValueError("run at the checkout root")
        directory = args.store.resolve()
        path = directory / "objective.json"
        create = args.action == "init"
        if create:
            plan = read(args.plan)
            digest = validate(plan)
            base = snapshot(revision("HEAD"))
        with locked(directory, root, create, args.action == "status") as fd:
            if create:
                state = dict(version=1, root=str(root), base=base, goal=plan["goal"], risk=args.risk,
                             checks={k: v.get("after", []) for k, v in plan["checks"].items()},
                             remaining=plan["attempts"], digest=digest, active=None, failures={}, results={}, notes={})
                save(path, state)
            else:
                state = read(path)
            if state["version"] != 1 or state["root"] != str(root):
                raise ValueError("objective belongs to another version or checkout")
            head = revision("HEAD") if args.action == "status" else snapshot(state["base"])
            if args.action == "note":
                if (not args.decision.strip() or git("ls-files", "-z", "--", ":(literal)" + args.file)
                        != os.fsencode(args.file) + b"\0"):
                    raise ValueError("supply a tracked path and a decision")
                state["notes"][args.file] = dict(head=head, decision=args.decision)
                save(path, state)
            elif args.action == "run":
                run(path, state, args, head, fd)
            elif args.action == "verify":
                verify(state, args, head)
            current = revision("HEAD")
            dirty = bool(git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"))
            if args.action == "verify" and (dirty or current != head):
                raise ValueError("checkout changed during verification")
            head = current
            ready, todo = pending(state, head)
            if dirty:
                ready, todo = [], list(state["checks"])
            notes = {name: data["decision"] for name, data in state["notes"].items()
                     if not git("diff", "--name-only", data["head"], head, "--", ":(literal)" + name)}
            print(json.dumps(dict(state, notes={} if dirty else notes, head=head, dirty=dirty,
                                  ready=ready if state["remaining"] and not state["active"] else [], pending=todo,
                                  verified=args.action == "verify")))
            return int(args.action == "run" and bool(todo))
    except (ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
