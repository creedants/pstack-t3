"""Executable pins for the waiver table and the vocabulary table, plus the tracked-secret scan.

The waiver table in docs/light-mode/rules.md restates LIGHT_WAIVERS from
t3/scripts/_roles/mode.py. The vocabulary table in
t3/added/pstack-runtime/vocabulary.md must cover every FORBIDDEN pattern and
every RETIRED_TOOLS alias from _check/vocabulary.py. Both checkers fail with
the expected row instead of regenerating prose around the tables.
sensitive_scan reports tracked files that hold a thread id, a catalog
snapshot, or a credential-shaped token, one finding per line.
"""

import importlib.util
import re
from pathlib import Path

from .vocabulary import FORBIDDEN, RETIRED_TOOLS


WAIVER_RULES_REL = "docs/light-mode/rules.md"
VOCABULARY_REL = "t3/added/pstack-runtime/vocabulary.md"
SOURCE_CHECKOUT_MARKERS = ("scripts/build.py", "t3/scripts/roles.py")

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
WAIVER_ROW_TEMPLATE = "| <pstack says> | <T3 equivalent> |"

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


def _joined(steps):
    return ", ".join(steps or ("none",))


def waiver_expected_rows(waivers):
    """Full expected table rows for the playbook stems in waivers, other-playbooks last."""
    order = [stem for stem, _display in WAIVER_DISPLAY]
    stems = sorted({stem for stem, _attempt in waivers})
    stems.sort(key=lambda stem: (order.index(stem) if stem in order else len(order), stem))
    rows = []
    for stem in stems:
        first = _joined(waivers.get((stem, "first"), ()))
        retry = _joined(waivers.get((stem, "fix"), ()))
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
    """Return waiver-table diagnostics for the supplied playbooks and attempts."""
    lines = text.splitlines()
    header, rows = _table_block(text)
    if header is None:
        return [f"{rel}:1: waiver table is missing: expected a table with one row per playbook"]
    findings = []
    if _cells(lines[header - 1]) != WAIVER_HEADER_CELLS:
        findings.append(f"{rel}:{header}: waiver table header drift: expected '{WAIVER_HEADER_LINE}'")
    expected = waiver_expected_rows(waivers)
    expected_by_display = {_cells(row)[0]: row for row in expected}
    for stem, attempt in sorted(waivers):
        if attempt not in WAIVER_ATTEMPTS:
            display = _display_name(stem)
            findings.append(
                f"{rel}:{header}: waiver table drift: unknown attempt '{attempt}' "
                f"for playbook '{stem}': expected '{expected_by_display.get(display, WAIVER_ROW_TEMPLATE)}'"
            )
    for stem in sorted({stem for stem, _attempt in waivers}):
        fix = tuple(waivers.get((stem, "fix"), ()) or ())
        bounce = tuple(waivers.get((stem, "bounce"), ()) or ())
        if fix != bounce:
            display = _display_name(stem)
            findings.append(
                f"{rel}:{header}: waiver table drift: playbook '{display}' fix and bounce "
                f"differ: fix '{_joined(fix)}' bounce '{_joined(bounce)}': "
                f"expected '{expected_by_display.get(display, WAIVER_ROW_TEMPLATE)}'"
            )
    by_playbook = {}
    for number, line in rows:
        cells = _cells(line)
        if cells:
            if cells[0] in by_playbook:
                findings.append(
                    f"{rel}:{number}: waiver table drift: duplicate playbook row "
                    f"for '{cells[0]}': expected '{expected_by_display.get(cells[0], WAIVER_ROW_TEMPLATE)}'"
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
    for number, line in rows:
        cells = _cells(line)
        if cells and cells[0] not in expected_by_display:
            findings.append(f"{rel}:{number}: waiver table drift: unexpected row: {line.strip()[:120]}")
    return findings


def _source_checkout(root):
    return all((Path(root) / rel).is_file() for rel in SOURCE_CHECKOUT_MARKERS)


def waiver_table_findings(repo, waivers=None):
    """Waiver drift for the checkout at repo, with waivers loaded from its facade."""
    root = Path(repo)
    path = root / WAIVER_RULES_REL
    if not path.is_file():
        if not _source_checkout(root):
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


def forbidden_row_template(pattern):
    """The row shape a maintainer adds when FORBIDDEN gains a pattern."""
    return f"| <pstack says: {pattern}> | <In T3> |"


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


_SCHEDULE_ROW = "| `/loop`, hourly tick, automation, scheduled wakeup | `schedule_task`. See [Scheduling](SKILL.md#scheduling). |"
_PREVIEW_ROW = "| control-ui, browser MCP | T3 preview tools: `preview_open`, `preview_snapshot`, `preview_act`, `preview_evaluate`, `preview_recording_start`. `preview_act` takes one `action`: `click`, `type`, `press`, `hover`, `drag`, `select`, `upload`, or `scroll`. `preview_dialog` accepts or dismisses a browser dialog. |"
_QUEUE_ROW = "| queue of runs, pending request | `t3_queue` with an action; `t3_pending_request` with an action. |"
_THREAD_ROW = "| thread fork, merge back, transfer status, read thread configuration | Use `t3_thread_transfer` with `fork`, `merge_back`, or `status`. Read the configuration with `t3_thread_configure` and omit `modelSelection`. |"

RETIRED_ROWS = {
    "update_scheduled_task": _SCHEDULE_ROW,
    "preview_click": _PREVIEW_ROW,
    "preview_type": _PREVIEW_ROW,
    "preview_hover": _PREVIEW_ROW,
    "preview_select": _PREVIEW_ROW,
    "preview_drag": _PREVIEW_ROW,
    "preview_upload": _PREVIEW_ROW,
    "preview_press": _PREVIEW_ROW,
    "preview_scroll": _PREVIEW_ROW,
    "t3_queue_list": _QUEUE_ROW,
    "t3_queue_read": _QUEUE_ROW,
    "t3_queue_edit": _QUEUE_ROW,
    "t3_queue_cancel": _QUEUE_ROW,
    "t3_queue_reorder": _QUEUE_ROW,
    "t3_queue_promote_to_steer": _QUEUE_ROW,
    "t3_pending_request_list": _QUEUE_ROW,
    "t3_pending_request_read": _QUEUE_ROW,
    "t3_pending_request_respond": _QUEUE_ROW,
    "t3_thread_fork": _THREAD_ROW,
    "t3_thread_merge_back": _THREAD_ROW,
    "t3_thread_transfers": _THREAD_ROW,
    "t3_thread_configuration": _THREAD_ROW,
}


def retired_coverages(tools=None):
    """(alias, replacement, expected row) for every live retired-tool alias."""
    live = tools if tools is not None else RETIRED_TOOLS
    return [(alias, replacement, RETIRED_ROWS.get(alias, ""))
            for alias, replacement in sorted(live.items())]


def retired_row_template(alias, replacement):
    """The row shape a maintainer adds when a retired alias has no row."""
    return f"| <pstack says: {alias}> | <In T3: {replacement}> |"


def _row_covered(parsed_rows, expected):
    want = _cells(expected)
    return any(cells == want for cells in parsed_rows)


def check_vocabulary_table(text, coverages, retired_rows, rel=VOCABULARY_REL):
    """Return vocabulary diagnostics for missing coverage and mismatched expected rows."""
    header, rows = _table_block(text)
    if header is None:
        return [f"{rel}:1: vocabulary table is missing: expected a table with one row per mechanism"]
    at = header
    parsed_rows = [_cells(line) for _number, line in rows]
    findings = []
    reported_rows = set()
    for pattern, markers, expected in coverages:
        if not markers:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row for forbidden pattern {pattern!r}: "
                f"add a markers entry and a row like '{forbidden_row_template(pattern)}'"
            )
            continue
        if not expected:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row for forbidden pattern {pattern!r}: "
                f"expected '{forbidden_row_template(pattern)}'"
            )
            continue
        if expected in reported_rows:
            continue
        reported_rows.add(expected)
        if not _row_covered(parsed_rows, expected):
            findings.append(
                f"{rel}:{at}: vocabulary covers no row holding {markers[0]!r} "
                f"for forbidden pattern {pattern!r}: expected '{expected}'"
            )
    reported_retired = set()
    for alias, replacement, expected in retired_rows:
        if not expected:
            findings.append(
                f"{rel}:{at}: vocabulary covers no row for retired alias {alias!r} "
                f"({replacement!r}): add a row like '{retired_row_template(alias, replacement)}'"
            )
            continue
        if expected in reported_retired:
            continue
        reported_retired.add(expected)
        if not _row_covered(parsed_rows, expected):
            findings.append(
                f"{rel}:{at}: vocabulary covers no row holding {replacement!r} "
                f"for retired alias {alias!r}: expected '{expected}'"
            )
    return findings


def vocabulary_table_findings(repo, coverages=None, retired_rows=None):
    """Vocabulary coverage for the checkout at repo, defaulting to live code data."""
    root = Path(repo)
    path = root / VOCABULARY_REL
    live_coverages = coverages is None
    live_retired = retired_rows is None
    if not path.is_file():
        if not _source_checkout(root):
            return []
        if coverages is None:
            coverages = forbidden_coverages()
        if retired_rows is None:
            retired_rows = retired_coverages()
        return check_vocabulary_table(
            "| pstack says | In T3 |\n| --- | --- |\n", coverages, retired_rows
        )
    if coverages is None:
        coverages = forbidden_coverages()
    if retired_rows is None:
        retired_rows = retired_coverages()
    body = path.read_text(encoding="utf-8")
    findings = check_vocabulary_table(body, coverages, retired_rows)
    header, _rows = _table_block(body)
    at = header or 1
    if live_coverages:
        live_patterns = {pattern for pattern, _reason in FORBIDDEN}
        for pattern, (_markers, expected) in FORBIDDEN_MARKERS.items():
            if pattern not in live_patterns:
                findings.append(
                    f"{VOCABULARY_REL}:{at}: vocabulary coverage lists forbidden pattern "
                    f"{pattern!r} that FORBIDDEN no longer holds: expected no coverage; "
                    f"covered row '{expected}'"
                )
    if live_retired:
        live_aliases = set(RETIRED_TOOLS)
        for alias, expected in RETIRED_ROWS.items():
            if alias not in live_aliases:
                findings.append(
                    f"{VOCABULARY_REL}:{at}: vocabulary coverage lists retired alias "
                    f"{alias!r} that RETIRED_TOOLS no longer holds: expected no coverage; "
                    f"covered row '{expected}'"
                )
    return findings
