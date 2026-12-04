"""Executable pins for the waiver table and the vocabulary table, plus the tracked-secret scan.

The waiver table in docs/light-mode/rules.md restates LIGHT_WAIVERS from
t3/scripts/_roles/mode.py. The vocabulary table in
t3/added/pstack-runtime/vocabulary.md must cover every FORBIDDEN pattern and
every RETIRED_TOOLS replacement from _check/vocabulary.py. Both checkers fail
with the exact expected row instead of regenerating prose around the tables.
sensitive_scan reports tracked files that hold a thread id, a catalog
snapshot, or a credential-shaped token, one finding per line.
"""

import importlib.util
import re
import subprocess
from pathlib import Path

from .vocabulary import FORBIDDEN, RETIRED_TOOLS


WAIVER_RULES_REL = "docs/light-mode/rules.md"
VOCABULARY_REL = "t3/added/pstack-runtime/vocabulary.md"

WAIVER_DISPLAY = (
    ("feature", "Feature"),
    ("bug-fix", "Bug fix"),
    ("refactoring", "Refactoring"),
    ("perf-issue", "Perf issue"),
    ("hillclimb", "Hillclimb"),
    ("authoring-a-skill", "Authoring a skill"),
)
WAIVER_OTHER_ROW = "| Every other playbook | none | none |"
WAIVER_HEADER_LINE = "| Playbook | `first` | `fix` and `bounce` |"
WAIVER_HEADER_CELLS = ["Playbook", "first", "fix and bounce"]
WAIVER_ATTEMPTS = ("first", "fix", "bounce")

TABLE_SEPARATOR = re.compile(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?")


def load_waivers(roles_py):
    """LIGHT_WAIVERS from the roles facade at roles_py, the way tree.py loads it."""
    spec = importlib.util.spec_from_file_location("pstack_roles", roles_py)
    roles = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(roles)
    return dict(roles.LIGHT_WAIVERS)


def _display_name(stem):
    for known, display in WAIVER_DISPLAY:
        if known == stem:
            return display
    return stem.replace("-", " ").capitalize()


def waiver_expected_rows(waivers):
    """Full expected table rows for the playbook stems in waivers, other-playbooks last."""
    order = [stem for stem, _display in WAIVER_DISPLAY]
    stems = sorted({stem for stem, _attempt in waivers})
    stems.sort(key=lambda stem: (order.index(stem) if stem in order else len(order), stem))
    rows = []
    for stem in stems:
        first = ", ".join(waivers.get((stem, "first"), ()) or ("none",))
        retry = ", ".join(waivers.get((stem, "fix"), ()) or ("none",))
        rows.append(f"| {_display_name(stem)} | {first} | {retry} |")
    rows.append(WAIVER_OTHER_ROW)
    return rows


def _table_block(text):
    """Header line number and data rows for the first markdown table in text."""
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        if not line.lstrip().startswith("|"):
            continue
        if number < len(lines) and TABLE_SEPARATOR.fullmatch(lines[number].strip()):
            rows = []
            for index in range(number + 1, len(lines)):
                candidate = lines[index]
                if not candidate.lstrip().startswith("|"):
                    break
                rows.append((index + 1, candidate))
            return number, rows
    return None, []


def _cells(line):
    return [cell.replace("`", "").strip() for cell in line.strip().strip("|").split("|")]


def check_waiver_table(text, waivers, rel=WAIVER_RULES_REL):
    """One finding per waiver drift, each naming the exact expected row."""
    lines = text.splitlines()
    header, rows = _table_block(text)
    if header is None:
        return [f"{rel}:1: waiver table is missing: expected a table with one row per playbook"]
    findings = []
    if _cells(lines[header - 1]) != WAIVER_HEADER_CELLS:
        findings.append(f"{rel}:{header}: waiver table header drift: expected '{WAIVER_HEADER_LINE}'")
    for stem, attempt in sorted(waivers):
        if attempt not in WAIVER_ATTEMPTS:
            findings.append(
                f"{rel}:{header}: waiver table drift: unknown attempt '{attempt}' "
                f"for playbook '{stem}': expected attempts first, fix, bounce"
            )
    for stem in sorted({stem for stem, _attempt in waivers}):
        fix = waivers.get((stem, "fix"))
        bounce = waivers.get((stem, "bounce"))
        if fix is not None and bounce is not None and tuple(fix) != tuple(bounce):
            display = _display_name(stem)
            first = ", ".join(waivers.get((stem, "first"), ()) or ("none",))
            retry = ", ".join(fix or ("none",))
            findings.append(
                f"{rel}:{header}: waiver table drift: playbook '{display}' fix and bounce "
                f"differ: expected '| {display} | {first} | {retry} |'"
            )
    expected = waiver_expected_rows(waivers)
    by_playbook = {}
    for number, line in rows:
        cells = _cells(line)
        if cells:
            if cells[0] in by_playbook:
                findings.append(
                    f"{rel}:{number}: waiver table drift: duplicate playbook row "
                    f"for '{cells[0]}': expected one row per playbook"
                )
            else:
                by_playbook[cells[0]] = (number, line)
    for row in expected:
        want = _cells(row)
        have = by_playbook.get(want[0])
        if have is None:
            findings.append(f"{rel}:{header}: waiver table drift: expected '{row}'")
        elif _cells(have[1]) != want:
            findings.append(f"{rel}:{have[0]}: waiver table drift: expected '{row}'")
    seen = {_cells(row)[0] for row in expected}
    for number, line in rows:
        cells = _cells(line)
        if cells and cells[0] not in seen:
            findings.append(f"{rel}:{number}: waiver table drift: unexpected row: {line.strip()[:120]}")
    return findings


def _witness_skills_present(root):
    return ((root / "skills" / "pstack-runtime" / "SKILL.md").is_file()
            and (root / "skills" / "setup-pstack" / "SKILL.md").is_file())


def _full_checkout(root):
    return (root / "docs").is_dir() and _witness_skills_present(root)


def waiver_table_findings(repo, waivers=None):
    """Waiver drift for the checkout at repo, with waivers loaded from its facade."""
    root = Path(repo)
    path = root / WAIVER_RULES_REL
    if not path.is_file():
        if not _full_checkout(root):
            return []
        if waivers is None:
            roles_py = root / "t3/scripts/roles.py"
            if not roles_py.is_file():
                return []
            waivers = load_waivers(roles_py)
        return [f"{WAIVER_RULES_REL}:1: waiver table is missing: expected '{row}'"
                for row in waiver_expected_rows(waivers)]
    if waivers is None:
        waivers = load_waivers(root / "t3/scripts/roles.py")
    return check_waiver_table(path.read_text(encoding="utf-8"), waivers)


FORBIDDEN_MARKERS = {
    r"subagent_type": (
        ("`delegate_task`",),
        "| subagent, worker, delegate, reviewer, runner, judge | A child task created with `delegate_task`, owned by this thread. |",
    ),
    r"environment: ?\"(?:cloud|local)\"": (
        ("run on this machine",),
        "| cloud worker | A child task. T3 children run on this machine, so they can reach local files, browsers, and auth. |",
    ),
    r"cloud_base_branch": (
        ("Name the branch in the brief",),
        "| `cloud_base_branch`, base branch | Name the branch in the brief. |",
    ),
    r"run_in_background": (
        ('`mode: "async"`',),
        '| background, `run_in_background` | `delegate_task` with `mode: "async"`. |',
    ),
    r"`Task`|Task tool|Task call|Task subagent|Task `model`": (
        ("child task",),
        "| subagent, worker, delegate, reviewer, runner, judge | A child task created with `delegate_task`, owned by this thread. |",
    ),
    r"pstack-models\.mdc|\.cursor/rules": (
        ("roles.json",),
        "| rule file, `pstack-models.mdc`, `.cursor/rules` | `roles.py` and `roles.json`; resolve the role the step names. |",
    ),
    r"(?<![\w/])/loop\b": (
        ("`schedule_task`",),
        "| `/loop`, hourly tick, automation, scheduled wakeup | `schedule_task`. See [Scheduling](SKILL.md#scheduling). |",
    ),
    r"AskQuestion": (
        ("host's question tool",),
        "| ask the user (`AskQuestion`) | The host's question tool if it has one, otherwise a short question in the reply. |",
    ),
    r"cursor-team-kit|Cursor's built-in": (
        ("cursor-team-kit",),
        "| plugin dependency, `cursor-team-kit` | No plugin; install the skill for every provider the user runs. |",
    ),
    r"agent-transcripts": (
        ("t3_thread_search",),
        "| transcript, chat history, cloud-agent URL | A T3 thread, read with `t3_thread_search` and `t3_thread_read`. |",
    ),
    r"inherit-parent": (
        ('"inherit"',),
        '| `inherit-parent`, `auto` | `"inherit"`. Omit `target` so the child inherits this thread\'s provider, model, and options. |',
    ),
    r"\b(?:claude-opus-5-5-max|claude-opus-5-5-xhigh|claude-fable-5-1-thinking-\w+|gpt-5\.6-sol-max|grok-4\.7-xhigh-fast|claude-opus-5-thinking-\w+)\b": (
        ("resolved through roles",),
        "| model slug, role model | A target `{providerInstanceId, model, options}` from `orchestrator_capabilities`, resolved through roles. See [Roles](SKILL.md#roles). |",
    ),
    r"cursor\.com/agents|cloud agent": (
        ("cloud worker",),
        "| cloud worker | A child task. T3 children run on this machine, so they can reach local files, browsers, and auth. |",
    ),
    (r"(?i)\b(?:pick|choose|select|raise|lower|change|use|set)\b"
     r"(?:(?![.!?]).){0,180}?"
     r"(?:reasoning level|effort level|fast or standard speed|fast mode|standard speed)"
     r"|\b(?:pick|choose|select)\b(?:(?![.!?]).){0,60}?\beffort\b"): (
        ("Subagents section",),
        "| reasoning level, effort level, speed | The Subagents section sets the seat; point at it through an override. |",
    ),
}


def forbidden_coverages():
    """(pattern, markers, expected row) for every FORBIDDEN entry, in order."""
    rows = []
    for pattern, _reason in FORBIDDEN:
        entry = FORBIDDEN_MARKERS.get(pattern)
        if entry is None:
            rows.append((pattern, (), ""))
        else:
            markers, expected = entry
            rows.append((pattern, markers, expected))
    return rows


_RETIRED_EXPECTED = {
    "schedule_task with scheduledTaskId":
        "| `/loop`, hourly tick, automation, scheduled wakeup | `schedule_task`. See [Scheduling](SKILL.md#scheduling). |",
    "preview_act with action":
        "| control-ui, browser MCP | T3 preview tools: `preview_open`, `preview_snapshot`, `preview_act`, `preview_evaluate`, `preview_recording_start`. `preview_act` takes one `action`: `click`, `type`, `press`, `hover`, `drag`, `select`, `upload`, or `scroll`. `preview_dialog` accepts or dismisses a browser dialog. |",
    "t3_queue with action":
        "| queue of runs, pending request | `t3_queue` with an action; `t3_pending_request` with an action. |",
    "t3_pending_request with action":
        "| queue of runs, pending request | `t3_queue` with an action; `t3_pending_request` with an action. |",
    "t3_thread_transfer with action":
        "| thread fork, merge back, transfer status, read thread configuration | Use `t3_thread_transfer` with `fork`, `merge_back`, or `status`. Read the configuration with `t3_thread_configure` and omit `modelSelection`. |",
    "t3_thread_configure with no modelSelection":
        "| thread fork, merge back, transfer status, read thread configuration | Use `t3_thread_transfer` with `fork`, `merge_back`, or `status`. Read the configuration with `t3_thread_configure` and omit `modelSelection`. |",
}


def retired_coverages(tools=None):
    """(replacement, expected row) for every distinct live retired-tool replacement."""
    live = sorted(set((tools if tools is not None else RETIRED_TOOLS).values()))
    return [(value, _RETIRED_EXPECTED.get(value, "")) for value in live]


def check_vocabulary_table(text, coverages, retired_rows, rel=VOCABULARY_REL):
    """One finding per uncovered mechanism, naming the pattern and the expected row."""
    header, rows = _table_block(text)
    if header is None:
        return [f"{rel}:1: vocabulary table is missing: expected a table with one row per mechanism"]
    at = header
    body = "\n".join(line for _, line in rows)
    findings = []
    for pattern, markers, expected in coverages:
        if not markers:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row for forbidden pattern {pattern!r}: "
                "add a markers entry and a covering row"
            )
        elif expected not in body:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row holding {markers[0]!r} "
                f"for forbidden pattern {pattern!r}: expected '{expected}'"
            )
    items = sorted(retired_rows.items()) if isinstance(retired_rows, dict) else list(retired_rows)
    for replacement, expected in items:
        if not expected:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row for {replacement!r}: add a row naming it here"
            )
        elif expected not in body:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row holding {replacement!r}: expected '{expected}'"
            )
    return findings


def vocabulary_table_findings(repo, coverages=None, retired_rows=None):
    """Vocabulary coverage for the checkout at repo, defaulting to live code data."""
    root = Path(repo)
    path = root / VOCABULARY_REL
    if not path.is_file():
        if not _full_checkout(root):
            return []
        if coverages is None:
            coverages = forbidden_coverages()
        if retired_rows is None:
            retired_rows = retired_coverages()
        return check_vocabulary_table(
            f"| pstack says | In T3 |\n| --- | --- |\n", coverages, retired_rows
        )
    if coverages is None:
        coverages = forbidden_coverages()
    live_retired = retired_rows is None
    if live_retired:
        retired_rows = retired_coverages()
    body = path.read_text(encoding="utf-8")
    findings = check_vocabulary_table(body, coverages, retired_rows)
    if live_retired:
        rows = [line for _, line in _table_block(body)[1]]
        text = "\n".join(rows)
        live_values = set(RETIRED_TOOLS.values())
        live_rows = {expected for _value, expected in retired_rows if expected}
        for value, expected in _RETIRED_EXPECTED.items():
            if value not in live_values:
                if expected and expected in text and expected not in live_rows:
                    findings.append(
                        f"{VOCABULARY_REL}:{_table_block(body)[0]}: vocabulary holds a stale row "
                        f"for {value!r}: expected no row naming it"
                    )
                elif value.split(" with")[0] in text:
                    findings.append(
                        f"{VOCABULARY_REL}:{_table_block(body)[0]}: vocabulary holds a stale row "
                        f"naming {value.split(' with')[0]!r}: expected no row for {value!r}"
                    )
    return findings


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
CATALOG_PARENT = re.compile(r'"parentThreadId"\s*:')
CATALOG_PROVIDERS = re.compile(r'"providers"\s*:')
_TOKEN_PATTERNS = (BEARER_TOKEN, SK_TOKEN, GH_TOKEN, XOX_TOKEN, AKIA_TOKEN)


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


def _scan_paths(root):
    root = Path(root)
    top = _checkout_top(root)
    if top is not None:
        try:
            proc = subprocess.run(
                ["git", "-C", str(top), "ls-files", "-z"],
                capture_output=True,
                timeout=30,
            )
        except OSError:
            proc = None
        if proc is not None and proc.returncode == 0:
            base = root.resolve()
            paths = []
            for entry in proc.stdout.split(b"\0"):
                if not entry:
                    continue
                full = top / entry.decode("utf-8", "surrogateescape")
                try:
                    full.resolve().relative_to(base)
                except ValueError:
                    continue
                if full.is_file():
                    paths.append(full)
            return sorted(paths, key=lambda path: path.relative_to(root).as_posix())
    return sorted(
        (path for path in root.rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(root).as_posix(),
    )


def sensitive_scan(repo, exempt=frozenset(), example_ids=frozenset()):
    """One finding per line holding a thread id, catalog snapshot, or token.

    Files under vendor, .git, and __pycache__, and paths in exempt, are
    skipped, as is any thread id in example_ids. Findings come in sorted path
    order and line order, with the path relative to repo in POSIX form.
    """
    root = Path(repo)
    findings = []
    for path in _scan_paths(root):
        rel = path.relative_to(root).as_posix()
        parts = Path(rel).parts
        if ".git" in parts or "__pycache__" in parts or parts[0] == "vendor":
            continue
        if rel in exempt:
            continue
        text = path.read_bytes().decode("utf-8", errors="replace")
        catalog = bool(CATALOG_PARENT.search(text) and CATALOG_PROVIDERS.search(text))
        for number, line in enumerate(text.splitlines(), 1):
            if any(match.group(0) not in example_ids for match in THREAD_ID.finditer(line)):
                findings.append(f"{rel}:{number}: holds a thread id")
            elif catalog and CATALOG_PROVIDERS.search(line):
                findings.append(f"{rel}:{number}: holds a catalog snapshot")
            elif any(match.group(0) not in example_ids
                     for regex in _TOKEN_PATTERNS for match in regex.finditer(line)):
                findings.append(f"{rel}:{number}: holds a credential token")
    return findings
