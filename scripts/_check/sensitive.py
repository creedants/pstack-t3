"""Find files that hold a thread id, a catalog snapshot, or a credential-shaped token.

sensitive_scan scans the Git-tracked files of a Git work tree, or every file of
any other tree, and reports one finding per matching line with the path
relative to the tree in POSIX form. A catalog is a JSON object whose own fields
include both parentThreadId and providers; the finding names the line of that
object's providers key.
"""

import bisect
import json
import os
import re
import subprocess
from pathlib import Path


THREAD_ID = re.compile(
    r"mcp:launch:[0-9a-f]{64}"
    r"|mcp:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)
BEARER_TOKEN = re.compile(r"Authorization\s*:\s*Bearer\s+[A-Za-z0-9\-_.~+/=]{8,}", re.IGNORECASE)
SK_TOKEN = re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9\-_]{12,}")
GH_TOKEN = re.compile(r"github_pat_[A-Za-z0-9_]{8,}|\bgh[op]_[A-Za-z0-9]{8,}")
XOX_TOKEN = re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{8,}")
AKIA_TOKEN = re.compile(r"\bAKIA[0-9A-Z]{16}\b")


def _catalog_key_pattern(key):
    parts = []
    for char in key:
        code = format(ord(char), "04x")
        escape = "".join(f"[{digit}{digit.upper()}]" if digit.isalpha() else digit for digit in code)
        parts.append(f"(?:{re.escape(char)}|\\\\u{escape})")
    return re.compile('"' + "".join(parts) + r'"\s*:')


CATALOG_PARENT = _catalog_key_pattern("parentThreadId")
CATALOG_PROVIDERS = _catalog_key_pattern("providers")
_TOKEN_PATTERNS = (BEARER_TOKEN, SK_TOKEN, GH_TOKEN, XOX_TOKEN, AKIA_TOKEN)

LINE_BOUNDARY = re.compile(r"\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")


def _line_starts(text):
    return [0] + [match.end() for match in LINE_BOUNDARY.finditer(text)]


def _line_number(starts, offset):
    return bisect.bisect_right(starts, offset)


def _token_text(span, start, end):
    raw = span[start + 1:end]
    if "\\" not in raw:
        return raw
    try:
        return json.loads(span[start:end + 1])
    except ValueError:
        return None


def _own_key_offset(span, key):
    """Offset of key inside the root object of a JSON span, or None when it is not a root key."""
    depth = 0
    index = 0
    while index < len(span):
        char = span[index]
        if char == '"':
            end = index + 1
            while end < len(span):
                if span[end] == "\\":
                    end += 2
                    continue
                if span[end] == '"':
                    break
                end += 1
            if depth == 1 and _token_text(span, index, end) == key:
                after = end + 1
                while after < len(span) and span[after] in " \t\r\n":
                    after += 1
                if span[after:after + 1] == ":":
                    return index
            index = end + 1
            continue
        if char in "{[":
            depth += 1
        elif char in "}]":
            depth -= 1
        index += 1
    return None


def _catalog_lines(text):
    """Line numbers of the providers key in each JSON object holding both catalog fields as its own."""
    if not (CATALOG_PARENT.search(text) and CATALOG_PROVIDERS.search(text)):
        return set()
    decoder = json.JSONDecoder()
    starts = _line_starts(text)
    lines = set()
    for match in re.finditer(r"\{", text):
        start = match.start()
        try:
            obj, end = decoder.raw_decode(text, start)
        except ValueError:
            continue
        if not isinstance(obj, dict) or "parentThreadId" not in obj or "providers" not in obj:
            continue
        offset = _own_key_offset(text[start:end], "providers")
        if offset is not None:
            lines.add(_line_number(starts, start + offset))
    return lines


def _checkout_top(repo):
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
            capture_output=True,
            timeout=30,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    top = proc.stdout.decode("utf-8", "surrogateescape").strip()
    return Path(top) if top else None


def _walk_files(root):
    for directory, dirs, files in os.walk(root):
        base = Path(directory)
        dirs[:] = [name for name in dirs if name not in (".git", "__pycache__")
                   and not (base == root and name == "vendor")]
        for name in files:
            yield base / name


def scan_paths(root, *, untracked=False):
    """Files inside root. Include nonignored working files only for the home path check."""
    root = Path(root).resolve()
    paths = None
    if _checkout_top(root) is not None:
        args = ["git", "-C", str(root), "ls-files", "-z", "--cached"]
        if untracked:
            args.extend(["--others", "--exclude-standard"])
        try:
            proc = subprocess.run(args, capture_output=True, timeout=30)
        except OSError:
            pass
        else:
            if proc.returncode == 0:
                paths = (root / os.fsdecode(entry) for entry in proc.stdout.split(b"\0") if entry)
    if paths is None:
        paths = _walk_files(root)
    files = set()
    for path in paths:
        rel = path.relative_to(root)
        if ".git" in rel.parts or "__pycache__" in rel.parts or rel.parts[0] == "vendor":
            continue
        if path.is_file() and path.resolve().is_relative_to(root):
            files.add(rel.as_posix())
    return sorted(files)


def sensitive_scan(repo, exempt=frozenset(), example_ids=frozenset()):
    """One finding per line holding a thread id, catalog snapshot, or token.

    Files under vendor, .git, and __pycache__, and paths in exempt, are
    skipped, as is any thread id in example_ids. Findings come in sorted path
    order and line order, with the path relative to repo in POSIX form.
    """
    root = Path(repo).resolve()
    findings = []
    for rel in scan_paths(root):
        if rel in exempt:
            continue
        text = (root / rel).read_bytes().decode("utf-8", errors="replace")
        catalog_lines = _catalog_lines(text)
        # A match confined to a line also matches the whole file. Recheck
        # candidates line by line for precedence, exemptions and line numbers.
        if not catalog_lines and not THREAD_ID.search(text) and not any(r.search(text) for r in _TOKEN_PATTERNS):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if any(match.group(0) not in example_ids for match in THREAD_ID.finditer(line)):
                findings.append(f"{rel}:{number}: holds a thread id")
            elif number in catalog_lines:
                findings.append(f"{rel}:{number}: holds a catalog snapshot")
            elif any(match.group(0) not in example_ids
                     for regex in _TOKEN_PATTERNS for match in regex.finditer(line)):
                findings.append(f"{rel}:{number}: holds a credential token")
    return findings
