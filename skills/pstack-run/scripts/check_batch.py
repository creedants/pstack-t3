"""Execute one explicitly independent batch under the objective's existing lock."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import contextlib
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def command(spec):
    if "oracle" not in spec:
        return spec["argv"], None
    source = Path(spec["oracle"]).resolve(strict=True)
    if source.is_relative_to(Path.cwd()):
        raise ValueError("keep independent acceptance code outside the checkout")
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError("independent acceptance code changed")
    # Run exactly the bytes checked above. Do not resolve imports from the checkout.
    return [sys.executable, "-I", "-B", "-"], data


def execute(argv, data, timeout, fds):
    started = time.monotonic()
    try:
        with subprocess.Popen(argv, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                              stdout=sys.stderr, start_new_session=True, pass_fds=fds) as process:
            try:
                process.communicate(input=data, timeout=timeout)
                status = "passed" if process.returncode == 0 else "failed"
            except BaseException as error:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                if not isinstance(error, subprocess.TimeoutExpired):
                    raise
                status = "timeout"
    except OSError as error:
        print(error, file=sys.stderr)
        status = "launch-failed"
    return dict(status=status, seconds=round(time.monotonic() - started, 3))


def select(ready, checks, slots):
    if not checks[ready[0]].get("parallel"):
        return ready[:1]
    return [name for name in ready if checks[name].get("parallel")][:slots]


def batch(commands, timeout, fds):
    if len(commands) == 1:
        name, cmd = next(iter(commands.items()))
        yield name, execute(*cmd, timeout, fds)
        return
    with ThreadPoolExecutor(max_workers=len(commands)) as pool:
        work = {pool.submit(execute, *cmd, timeout, fds): name for name, cmd in commands.items()}
        for task in as_completed(work):
            yield work[task], task.result()
