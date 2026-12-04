"""Executable pins for the waiver table and the vocabulary table.

The waiver table in docs/light-mode/rules.md restates LIGHT_WAIVERS from
t3/scripts/_roles/mode.py. The vocabulary table in
t3/added/pstack-runtime/vocabulary.md covers every FORBIDDEN pattern and every
RETIRED_TOOLS alias from _check/vocabulary.py. One shared parser reads
both tables, and one comparator reports header drift, duplicate rows, missing
rows, and, when asked, unexpected rows by line, naming the expected row or the
row template in each duplicate, missing, or mismatched row finding. The
tracked-secret scan lives in _check/sensitive.py.
"""

import importlib.util
import re
from pathlib import Path

from .fragments import _fence_open, _is_fence_close
from .vocabulary import (
    FORBIDDEN,
    RETIRED_ROWS,
    RETIRED_ROW_RENDERERS,
    RETIRED_ROW_SLOTS,
    RETIRED_TOOLS,
    _SCHEDULE_ROW,
    _wording,
    retired_expected_rows,
    retired_row,
)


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
WAIVER_ATTEMPTS = ("first", "fix", "bounce")
WAIVER_ROW_TEMPLATE = "| <playbook> | <first steps> | <fix and bounce steps> |"

VOCABULARY_HEADER_LINE = "| pstack says | In T3 |"
VOCABULARY_ROW_TEMPLATE = "| <pstack says: mechanism> | <In T3> |"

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


def table_block(text):
    """Return the header line number, header text, and numbered rows, or (None, None, [])."""
    lines = text.splitlines()
    fence = None
    for number, line in enumerate(lines, 1):
        if fence is not None:
            if _is_fence_close(line, fence[0], fence[1]):
                fence = None
            continue
        opened = _fence_open(line)
        if opened is not None:
            fence = opened
            continue
        if not line.lstrip().startswith("|"):
            continue
        if number >= len(lines):
            continue
        separator = lines[number]
        if _fence_open(separator) is not None:
            fence = _fence_open(separator)
            continue
        if not TABLE_SEPARATOR.fullmatch(separator.strip()):
            continue
        header_count = len(cells(line))
        if len(cells(separator)) != header_count:
            return number, line, []
        rows = []
        for index in range(number + 1, len(lines)):
            candidate = lines[index]
            if _fence_open(candidate) is not None:
                break
            if candidate.strip() == "":
                break
            if "|" not in candidate:
                break
            rows.append((index + 1, candidate))
        return number, line, rows
    return None, None, []


def cells(line):
    """Cell text of one table line, keeping a trailing empty cell visible."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.replace("`", "").strip() for cell in stripped.split("|")]


def compare_rows(rel, label, expected_header_line, expected_rows, text, template, reject_extra):
    """Row diagnostics for one document table against its expected rows.

    A row matches only when its whole cell list equals the expected row's cell
    list. Reports a missing table, a separator cell count mismatch, header
    drift, duplicate first cells, drift for each expected row, and, when
    reject_extra is true, unexpected doc rows.
    """
    header, header_line, rows = table_block(text)
    if header is None:
        return [f"{rel}:1: {label} is missing: expected '{row}'" for row in expected_rows]
    lines = text.splitlines()
    separator = lines[header] if header < len(lines) else ""
    if TABLE_SEPARATOR.fullmatch(separator.strip()):
        header_count = len(cells(header_line))
        separator_count = len(cells(separator))
        if separator_count != header_count:
            return [f"{rel}:{header}: {label} separator has {separator_count} cells, "
                    f"header has {header_count}: expected '{expected_header_line}'"]
    findings = []
    if cells(header_line) != cells(expected_header_line):
        findings.append(f"{rel}:{header}: {label} header drift: expected '{expected_header_line}'")
    expected_by_first = {}
    for row in expected_rows:
        want = cells(row)
        first = want[0] if want else ""
        if first not in expected_by_first:
            expected_by_first[first] = row
    seen = {}
    for number, line in rows:
        row_cells = cells(line)
        first = row_cells[0] if row_cells else ""
        if first in seen:
            findings.append(
                f"{rel}:{number}: {label} duplicate row for '{first}': "
                f"expected '{expected_by_first.get(first, template)}'"
            )
        else:
            seen[first] = (number, line)
    for row in expected_rows:
        want = cells(row)
        have = seen.get(want[0]) if want else None
        if have is None:
            findings.append(f"{rel}:{header}: {label} drift: expected '{row}'")
        elif cells(have[1]) != want:
            findings.append(f"{rel}:{have[0]}: {label} drift: expected '{row}'")
    if reject_extra:
        for number, line in rows:
            row_cells = cells(line)
            first = row_cells[0] if row_cells else ""
            if first not in expected_by_first:
                findings.append(f"{rel}:{number}: {label} drift: unexpected row: {line.strip()[:120]}")
    return findings


def waiver_findings(text, waivers, rel=WAIVER_RULES_REL):
    """Waiver diagnostics for a document holding the waiver table."""
    header, _header_line, _rows = table_block(text)
    expected = waiver_expected_rows(waivers)
    expected_by_display = {}
    for row in expected:
        row_cells = cells(row)
        if row_cells and row_cells[0] not in expected_by_display:
            expected_by_display[row_cells[0]] = row
    findings = []
    if header is not None:
        at = header
        for stem, attempt in sorted(waivers):
            if attempt not in WAIVER_ATTEMPTS:
                display = _display_name(stem)
                findings.append(
                    f"{rel}:{at}: waiver table drift: unknown attempt '{attempt}' "
                    f"for playbook '{stem}': expected '{expected_by_display.get(display, WAIVER_ROW_TEMPLATE)}'"
                )
        for stem in sorted({stem for stem, _attempt in waivers}):
            fix = tuple(waivers.get((stem, "fix"), ()) or ())
            bounce = tuple(waivers.get((stem, "bounce"), ()) or ())
            if fix != bounce:
                display = _display_name(stem)
                findings.append(
                    f"{rel}:{at}: waiver table drift: playbook '{display}' fix and bounce "
                    f"differ: fix '{_joined(fix)}' bounce '{_joined(bounce)}': "
                    f"expected '{expected_by_display.get(display, WAIVER_ROW_TEMPLATE)}'"
                )
    findings.extend(compare_rows(rel, "waiver table", WAIVER_HEADER_LINE, expected, text, WAIVER_ROW_TEMPLATE, True))
    return findings


def _source_checkout(root):
    return all((Path(root) / rel).is_file() for rel in SOURCE_CHECKOUT_MARKERS)


def waiver_table_findings(repo, waivers=None):
    """Waiver drift for the checkout at repo, with waivers loaded from its facade."""
    root = Path(repo)
    path = root / WAIVER_RULES_REL
    if waivers is None:
        roles_py = root / "t3/scripts/roles.py"
        if not roles_py.is_file():
            return []
        waivers = load_waivers(roles_py)
    if not path.is_file():
        if not _source_checkout(root):
            return []
        return compare_rows(WAIVER_RULES_REL, "waiver table", WAIVER_HEADER_LINE,
                            waiver_expected_rows(waivers), "", WAIVER_ROW_TEMPLATE, True)
    return waiver_findings(path.read_text(encoding="utf-8"), waivers)


def forbidden_row_template(pattern):
    """The row shape a maintainer adds when FORBIDDEN gains a pattern."""
    return f"| <pstack says: {pattern}> | <In T3> |"


def retired_row_template(alias, replacement):
    """The row shape a maintainer adds when a retired alias has no row."""
    return f"| <pstack says: {alias}> | <In T3: {replacement}> |"


FORBIDDEN_ROWS = {
    r"subagent_type": "| subagent, worker, delegate, reviewer, runner, judge | A child task created with `delegate_task`, owned by this thread. |",
    r"environment: ?\"(?:cloud|local)\"": "| cloud worker | A child task. T3 children run on this machine, so they can reach local files, browsers, and auth. |",
    r"cloud_base_branch": "| `cloud_base_branch`, base branch | Name the branch in the brief. |",
    r"run_in_background": '| background, `run_in_background` | `delegate_task` with `mode: "async"`. |',
    r"`Task`|Task tool|Task call|Task subagent|Task `model`": "| subagent, worker, delegate, reviewer, runner, judge | A child task created with `delegate_task`, owned by this thread. |",
    r"pstack-models\.mdc|\.cursor/rules": "| rule file, `pstack-models.mdc`, `.cursor/rules` | `roles.py` and `roles.json`; resolve the role the step names. |",
    r"(?<![\w/])/loop\b": _SCHEDULE_ROW,
    r"AskQuestion": "| ask the user (`AskQuestion`) | The host's question tool if it has one, otherwise a short question in the reply. |",
    r"cursor-team-kit|Cursor's built-in": "| plugin dependency, `cursor-team-kit` | No plugin; install the skill for every provider the user runs. |",
    r"agent-transcripts": "| transcript, chat history, cloud-agent URL | A T3 thread, read with `t3_thread_search` and `t3_thread_read`. |",
    r"inherit-parent": '| `inherit-parent`, `auto` | `"inherit"`. Omit `target` so the child inherits this thread\'s provider, model, and options. |',
    r"\b(?:claude-opus-5-5-max|claude-opus-5-5-xhigh|claude-fable-5-1-thinking-\w+|gpt-5\.6-sol-max|grok-4\.7-xhigh-fast|claude-opus-5-thinking-\w+)\b": "| model slug, role model | A target `{providerInstanceId, model, options}` from `orchestrator_capabilities`, resolved through roles. See [Roles](SKILL.md#roles). |",
    r"cursor\.com/agents|cloud agent": "| cloud worker | A child task. T3 children run on this machine, so they can reach local files, browsers, and auth. |",
    (r"(?i)\b(?:pick|choose|select|raise|lower|change|use|set)\b"
     r"(?:(?![.!?]).){0,180}?"
     r"(?:reasoning level|effort level|fast or standard speed|fast mode|standard speed)"
     r"|\b(?:pick|choose|select)\b(?:(?![.!?]).){0,60}?\beffort\b"): "| reasoning level, effort level, speed | The Subagents section sets the seat; point at it through an override. |",
}

def _live_patterns(live_forbidden):
    """Pattern strings from a FORBIDDEN-style pair list or a plain pattern iterable."""
    return [entry[0] if isinstance(entry, (tuple, list)) else entry for entry in live_forbidden]


def _live_replacements(live_retired):
    """Alias to replacement mapping from a RETIRED_TOOLS-style mapping or alias iterable."""
    if isinstance(live_retired, dict):
        return dict(live_retired)
    return {alias: None for alias in live_retired}


def forbidden_coverage_findings(rel, line, rows, live):
    """Registry drift for FORBIDDEN patterns: unregistered live entries and stale rows."""
    patterns = _live_patterns(live)
    known = set(patterns)
    findings = []
    for pattern in patterns:
        if pattern not in rows:
            findings.append(
                f"{rel}:{line}: vocabulary covers no row for forbidden pattern {pattern!r}: "
                f"add a row like '{forbidden_row_template(pattern)}'"
            )
    for pattern in rows:
        if pattern not in known:
            findings.append(
                f"{rel}:{line}: vocabulary coverage lists forbidden pattern {pattern!r} "
                f"that FORBIDDEN no longer holds: covered row '{rows[pattern]}'"
            )
    return findings


def retired_coverage_findings(rel, line, rows, slots, live, renderers=None):
    """Registry drift for retired aliases: unregistered, repointed, and misworded entries."""
    if slots is None:
        slots = RETIRED_ROW_SLOTS
    if renderers is None:
        renderers = RETIRED_ROW_RENDERERS
    replacements = _live_replacements(live)
    findings = []
    for alias, replacement in replacements.items():
        if alias not in rows or alias not in slots:
            findings.append(
                f"{rel}:{line}: vocabulary covers no row for retired alias {alias!r} "
                f"({replacement!r}): add a row like '{retired_row_template(alias, replacement)}'"
            )
            continue
        written = rows[alias]
        if replacement != written:
            live_copy = dict(replacements)
            live_copy[alias] = written
            covered = retired_row(slots[alias], live_copy, slots, renderers)
            if covered is None:
                covered = retired_row_template(alias, written)
            findings.append(
                f"{rel}:{line}: vocabulary covers no row for retired alias {alias!r} "
                f"with replacement {replacement!r}: the coverage was written for {written!r}: "
                f"expected a row for {replacement!r}, currently covered by '{covered}'"
            )
    for slot in dict.fromkeys(slots.values()):
        row = retired_row(slot, replacements, slots, renderers)
        if row is None:
            continue
        named = set()
        for alias, replacement in replacements.items():
            if slots.get(alias) != slot or replacement is None:
                continue
            wording = _wording(replacement)
            if wording in named:
                continue
            named.add(wording)
            if wording not in row:
                findings.append(
                    f"{rel}:{line}: vocabulary row for retired alias {alias!r} "
                    f"with replacement {replacement!r} does not name it: covered row '{row}'"
                )
    for alias in slots:
        if alias not in replacements:
            written = rows.get(alias)
            row = retired_row(slots[alias], replacements, slots, renderers)
            if row is None:
                row = retired_row_template(alias, written)
            findings.append(
                f"{rel}:{line}: vocabulary coverage lists retired alias {alias!r} "
                f"that RETIRED_TOOLS no longer holds: expected no coverage; "
                f"covered replacement {written!r}: covered row '{row}'"
            )
    return findings


def expected_vocabulary_rows(forbidden_rows, slots, live_forbidden, live_retired, renderers=None):
    """Forbidden rows for live registered patterns, then rendered rows for live slotted aliases, in slot order."""
    if renderers is None:
        renderers = RETIRED_ROW_RENDERERS
    if slots is None:
        slots = RETIRED_ROW_SLOTS
    patterns = set(_live_patterns(live_forbidden))
    expected = []
    for pattern in forbidden_rows:
        if pattern in patterns and forbidden_rows[pattern] not in expected:
            expected.append(forbidden_rows[pattern])
    for row in retired_expected_rows(live_retired, slots, renderers):
        if row not in expected:
            expected.append(row)
    return expected


def vocabulary_findings(text, forbidden_rows, retired_rows, live_forbidden, live_retired,
                         rel=VOCABULARY_REL, retired_slots=None, retired_renderers=None):
    """Vocabulary diagnostics: registry coverage, then the table rows."""
    if retired_slots is None:
        retired_slots = RETIRED_ROW_SLOTS
    if retired_renderers is None:
        retired_renderers = RETIRED_ROW_RENDERERS
    header, _header_line, _rows = table_block(text)
    at = header or 1
    findings = forbidden_coverage_findings(rel, at, forbidden_rows, live_forbidden)
    findings.extend(retired_coverage_findings(rel, at, retired_rows, retired_slots, live_retired, retired_renderers))
    expected = expected_vocabulary_rows(forbidden_rows, retired_slots, live_forbidden,
                                        live_retired, retired_renderers)
    findings.extend(compare_rows(rel, "vocabulary table", VOCABULARY_HEADER_LINE, expected,
                                 text, VOCABULARY_ROW_TEMPLATE, False))
    return findings


def vocabulary_table_findings(repo, forbidden_rows=None, retired_rows=None, retired_slots=None, retired_renderers=None):
    """Vocabulary coverage for the checkout at repo, using the module registries and live code data."""
    if forbidden_rows is None:
        forbidden_rows = FORBIDDEN_ROWS
    if retired_rows is None:
        retired_rows = RETIRED_ROWS
    if retired_slots is None:
        retired_slots = RETIRED_ROW_SLOTS
    if retired_renderers is None:
        retired_renderers = RETIRED_ROW_RENDERERS
    live_forbidden = FORBIDDEN
    live_retired = RETIRED_TOOLS
    root = Path(repo)
    path = root / VOCABULARY_REL
    if not path.is_file():
        if not _source_checkout(root):
            return []
        return compare_rows(VOCABULARY_REL, "vocabulary table", VOCABULARY_HEADER_LINE,
                            expected_vocabulary_rows(forbidden_rows, retired_slots,
                                                    live_forbidden, live_retired,
                                                    retired_renderers),
                            "", VOCABULARY_ROW_TEMPLATE, False)
    return vocabulary_findings(path.read_text(encoding="utf-8"), forbidden_rows, retired_rows,
                               live_forbidden, live_retired, VOCABULARY_REL, retired_slots, retired_renderers)
