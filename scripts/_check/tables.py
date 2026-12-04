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
from pathlib import Path

from .vocabulary import FORBIDDEN, RETIRED_TOOLS


WAIVER_RULES_REL = "docs/light-mode/rules.md"
VOCABULARY_REL = "t3/added/pstack-runtime/vocabulary.md"

# Doc order, with the display names the doc uses today. The last row covers
# every playbook LIGHT_WAIVERS does not know.
WAIVER_DISPLAY = (
    ("feature", "Feature"),
    ("bug-fix", "Bug fix"),
    ("refactoring", "Refactoring"),
    ("perf-issue", "Perf issue"),
    ("hillclimb", "Hillclimb"),
    ("authoring-a-skill", "Authoring a skill"),
)
WAIVER_OTHER_ROW = "| Every other playbook | none | none |"

TABLE_SEPARATOR = re.compile(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?")


def load_waivers(roles_py):
    """LIGHT_WAIVERS from the roles facade at roles_py, the way tree.py loads it."""
    spec = importlib.util.spec_from_file_location("pstack_roles", roles_py)
    roles = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(roles)
    return dict(roles.LIGHT_WAIVERS)


def waiver_expected_rows(waivers):
    """Full expected table rows from waivers, in doc order, other-playbooks last."""
    rows = []
    for stem, display in WAIVER_DISPLAY:
        first = ", ".join(waivers[(stem, "first")] or ("none",))
        retry = ", ".join(waivers[(stem, "fix")] or ("none",))
        rows.append(f"| {display} | {first} | {retry} |")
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
    """One finding per drifted waiver row, naming the exact expected row."""
    header, rows = _table_block(text)
    if header is None:
        return [f"{rel}:1: waiver table is missing: expected a table with one row per playbook"]
    expected = waiver_expected_rows(waivers)
    by_playbook = {}
    findings = []
    for number, line in rows:
        cells = _cells(line)
        if cells:
            by_playbook.setdefault(cells[0], (number, line))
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


def waiver_table_findings(repo, waivers=None):
    """Waiver drift for the checkout at repo, with waivers loaded from its facade."""
    root = Path(repo)
    if waivers is None:
        waivers = load_waivers(root / "t3/scripts/roles.py")
    path = root / WAIVER_RULES_REL
    if not path.is_file():
        return [f"{WAIVER_RULES_REL}:1: waiver table is missing: expected a table with one row per playbook"]
    return check_waiver_table(path.read_text(encoding="utf-8"), waivers)


# Each FORBIDDEN pattern maps to the markers a vocabulary row must hold and
# the exact expected covering row the finding names when no row holds them.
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
        "| model slug, role model | A target `{providerInstanceId}, {model}, {options}` from `orchestrator_capabilities`, resolved through roles. See [Roles](SKILL.md#roles). |",
    ),
    r"cursor\.com/agents|cloud agent": (
        ("cloud worker",),
        "| cloud worker | A child task. T3 children run on this machine, so they can reach local files, browsers, and auth. |",
    ),
}

# The long chooser pattern keys on its closing clause, which names the T3 section.
CHOOSER_CLAUSE = "point at the Subagents section through an override"


def forbidden_coverages():
    """(pattern, markers, expected row) for every FORBIDDEN entry, in order."""
    rows = []
    for pattern, _reason in FORBIDDEN:
        if "reasoning level" in pattern:
            rows.append((pattern, ("Subagents section",),
                         "| reasoning level, effort level, speed | The Subagents section sets the seat; point at it through an override. |"))
        elif pattern not in FORBIDDEN_MARKERS:
            rows.append((pattern, (), ""))
        else:
            markers, expected = FORBIDDEN_MARKERS[pattern]
            rows.append((pattern, markers, expected))
    return rows


# Each distinct RETIRED_TOOLS replacement maps to the exact expected row that
# must name it. Retired names never appear in the doc: the checkout scan would
# report them, so coverage is through the replacement.
RETIRED_ROWS = {
    "schedule_task with scheduledTaskId":
        "| `/loop`, hourly tick, automation, scheduled wakeup | `schedule_task`. See [Scheduling](SKILL.md#scheduling). |",
    "preview_act with action":
        "| control-ui, browser MCP | T3 preview tools: `preview_open`, `preview_snapshot`, `preview_act`, `preview_evaluate`, `preview_recording_start`. `preview_act` takes one `action`: `click`, `type`, `press`, `hover`, `drag`, `select`, `upload`, or `scroll`. `preview_dialog` accepts or dismisses a browser dialog. |",
    "t3_queue with action":
        "| queue of runs, pending request | `t3_queue` with an action; `t3_pending_request` with an action. |",
    "t3_pending_request with action":
        "| queue of runs, pending request | `t3_queue` with an action; `t3_pending_request` with an action. |",
    "t3_thread_transfer with action":
        "| thread fork, merge back, transfers, configuration | `t3_thread_transfer` with an action; `t3_thread_configure` with no modelSelection. |",
    "t3_thread_configure with no modelSelection":
        "| thread fork, merge back, transfers, configuration | `t3_thread_transfer` with an action; `t3_thread_configure` with no modelSelection. |",
}


def check_vocabulary_table(text, coverages, retired_rows, rel=VOCABULARY_REL):
    """One finding per uncovered mechanism, naming the exact expected row."""
    header, rows = _table_block(text)
    if header is None:
        return [f"{rel}:1: vocabulary table is missing: expected a table with one row per mechanism"]
    at = header
    body = "\n".join(line for _, line in rows)
    findings = []
    for _pattern, markers, expected in coverages:
        if not markers:
            findings.append(f"{rel}:{at}: vocabulary covers no row for a forbidden pattern: add a row and a marker")
        elif not all(marker in body for marker in markers):
            findings.append(f"{rel}:{at}: vocabulary covers no row holding {markers[0]!r}: expected '{expected}'")
    for replacement in sorted(retired_rows):
        expected = retired_rows.get(replacement)
        if expected is None:
            findings.append(f"{rel}:{at}: vocabulary covers no row for {replacement}: add a row and name it here")
        elif replacement.split(" with")[0] not in body:
            findings.append(f"{rel}:{at}: vocabulary covers no row holding {replacement!r}: expected '{expected}'")
    return findings


def vocabulary_table_findings(repo, coverages=None, retired_rows=None):
    """Vocabulary coverage for the checkout at repo, defaulting to live code data."""
    root = Path(repo)
    if coverages is None:
        coverages = forbidden_coverages()
    if retired_rows is None:
        retired_rows = RETIRED_ROWS
    path = root / VOCABULARY_REL
    if not path.is_file():
        return [f"{VOCABULARY_REL}:1: vocabulary table is missing: expected a table with one row per mechanism"]
    return check_vocabulary_table(path.read_text(encoding="utf-8"), coverages, retired_rows)


THREAD_ID = re.compile(
    r"mcp:launch:[0-9a-f]{64}"
    r"|mcp:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
)
BEARER_TOKEN = re.compile(r"Bearer\s+[A-Za-z0-9\-_.~+/=]{8,}")
SK_TOKEN = re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9\-_]{12,}")
GH_TOKEN = re.compile(r"github_pat_[A-Za-z0-9_]{8,}|\bgh[op]_[A-Za-z0-9]{8,}")
XOX_TOKEN = re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{8,}")
AKIA_TOKEN = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
PARENT_THREAD_KEY = '"parentThreadId"'
PROVIDERS_KEY = '"providers"'


def _placeholder(match):
    return "example" in match.lower()


def sensitive_scan(repo, exempt=frozenset(), example_ids=frozenset()):
    """One finding per line holding a thread id, catalog snapshot, or token.

    Files under vendor, .git, and __pycache__, and paths in exempt, are
    skipped, as is any thread id in example_ids and any match holding a
    placeholder such as example. Findings come in sorted path order and line
    order, with the path relative to repo in POSIX form.
    """
    root = Path(repo)
    findings = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        parts = path.relative_to(root).parts
        if ".git" in parts or "__pycache__" in parts or parts[0] == "vendor":
            continue
        rel = "/".join(parts)
        if rel in exempt:
            continue
        text = path.read_bytes().decode("utf-8", errors="replace")
        lines = text.splitlines()
        catalog = PARENT_THREAD_KEY in text and PROVIDERS_KEY in text
        for number, line in enumerate(lines, 1):
            for match in THREAD_ID.finditer(line):
                if match.group(0) not in example_ids and not _placeholder(match.group(0)):
                    findings.append(f"{rel}:{number}: holds a thread id")
                    break
            else:
                if catalog and PROVIDERS_KEY in line:
                    findings.append(f"{rel}:{number}: holds a catalog snapshot")
                    continue
                for regex in (BEARER_TOKEN, SK_TOKEN, GH_TOKEN, XOX_TOKEN, AKIA_TOKEN):
                    match = regex.search(line)
                    if match and not _placeholder(match.group(0)):
                        findings.append(f"{rel}:{number}: holds a credential token")
                        break
    return findings
