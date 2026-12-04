if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

from tests import check_tables_helpers as helpers
from tests.check_tables_helpers import (
    check,
    tables_mod,
)

from _check.vocabulary import FORBIDDEN, RETIRED_TOOLS

import os
import unittest
from unittest import mock

from tests.check_tests.support import ROOT


def fence_git_environment():
    """Remove every GIT_* variable from os.environ and point GIT_CONFIG_GLOBAL and GIT_CONFIG_SYSTEM at the null device.

    A module cleanup restores os.environ to what it held at this call.
    """
    saved = dict(os.environ)

    def restore():
        os.environ.clear()
        os.environ.update(saved)

    unittest.addModuleCleanup(restore)
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        del os.environ[name]
    os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
    os.environ["GIT_CONFIG_SYSTEM"] = os.devnull


def setUpModule():
    fence_git_environment()


SYNTHETIC_FORBIDDEN_ROWS = {"PATTERN": "| alpha | one |"}
SYNTHETIC_EXPECTED_ROW = "| beta | `tool one` with `action` |"
SYNTHETIC_RETIRED_ROWS = {"tool one": "tool one with action"}
SYNTHETIC_RETIRED_SLOTS = {"tool one": "one"}
SYNTHETIC_RETIRED_RENDERERS = {"one": lambda word: f"| beta | {word('tool one')} |"}
SYNTHETIC_LIVE_FORBIDDEN = [("PATTERN", "reason")]
SYNTHETIC_LIVE_RETIRED = {"tool one": "tool one with action"}

PREVIEW_ROW = "| control-ui, browser MCP | T3 preview tools: `preview_open`, `preview_snapshot`, `preview_act`, `preview_evaluate`, `preview_recording_start`. Use `preview_act` with `action` (`click`, `type`, `press`, `hover`, `drag`, `select`, `upload`, or `scroll`). `preview_dialog` accepts or dismisses a browser dialog. |"
QUEUE_ROW = "| queue of runs, pending request | `t3_queue` with `action`; `t3_pending_request` with `action`. |"
THREAD_ROW = "| thread fork, merge back, transfer status, read thread configuration | Use `t3_thread_transfer` with `action` (`fork`, `merge_back`, or `status`). Read the configuration with `t3_thread_configure` with no `modelSelection`. |"
SCHEDULE_ROW = "| `/loop`, hourly tick, automation, scheduled wakeup | Use `schedule_task` to create a schedule. To update one, use `schedule_task` with `scheduledTaskId`. See [Scheduling](SKILL.md#scheduling). |"


def synthetic_text(*rows):
    return "\n".join(["# Vocabulary", "", "| pstack says | In T3 |", "| --- | --- |"] + list(rows)) + "\n"


class VocabularyTableTest(unittest.TestCase):
    def _directory(self):
        return helpers.make_directory(self.addCleanup)

    def _full_checkout(self):
        return helpers.full_checkout(self.addCleanup)

    def _vocabulary_checkout(self):
        return helpers.vocabulary_checkout(self.addCleanup)

    def _synthetic_findings(self, text, forbidden_rows=SYNTHETIC_FORBIDDEN_ROWS,
                            retired_rows=SYNTHETIC_RETIRED_ROWS,
                            live_forbidden=SYNTHETIC_LIVE_FORBIDDEN,
                            live_retired=SYNTHETIC_LIVE_RETIRED,
                            retired_slots=SYNTHETIC_RETIRED_SLOTS,
                            retired_renderers=SYNTHETIC_RETIRED_RENDERERS):
        return tables_mod.vocabulary_findings(text, forbidden_rows, retired_rows,
                                              live_forbidden, live_retired, rel="vocab.md",
                                              retired_slots=retired_slots,
                                              retired_renderers=retired_renderers)

    def test_a_removed_row_is_reported_with_the_exact_expected_row_fails_when_a_dropped_row_passes(self):
        self.assertEqual(
            self._synthetic_findings(synthetic_text(SYNTHETIC_EXPECTED_ROW)),
            ["vocab.md:3: vocabulary table drift: expected '| alpha | one |'"],
        )

    def test_a_removed_replacement_row_is_reported_with_its_expected_row_fails_when_a_dropped_row_passes(self):
        self.assertEqual(
            self._synthetic_findings(synthetic_text("| alpha | one |")),
            ["vocab.md:3: vocabulary table drift: expected '%s'" % SYNTHETIC_EXPECTED_ROW],
        )

    def test_a_covered_table_reports_nothing_fails_when_a_present_row_is_missed(self):
        self.assertEqual(
            self._synthetic_findings(synthetic_text("| alpha | one |", SYNTHETIC_EXPECTED_ROW)),
            [],
        )

    def test_every_live_forbidden_pattern_has_a_registry_row_fails_when_a_new_pattern_ships_without_coverage(self):
        uncovered = [pattern for pattern, _reason in FORBIDDEN
                     if pattern not in tables_mod.FORBIDDEN_ROWS]
        self.assertEqual(uncovered, [])

    def test_every_live_retired_alias_has_a_registry_row_fails_when_a_new_alias_ships_without_a_row(self):
        missing = sorted(alias for alias in RETIRED_TOOLS if alias not in tables_mod.RETIRED_ROWS)
        self.assertEqual(missing, [])

    def test_an_unregistered_retired_alias_names_its_row_template_fails_when_a_retired_tool_is_undocumented(self):
        self.assertEqual(
            self._synthetic_findings(synthetic_text("| alpha | one |"), retired_rows={}),
            ["vocab.md:3: vocabulary covers no row for retired alias 'tool one' "
             "('tool one with action'): add a row like "
             "'| <pstack says: tool one> | <In T3: tool one with action> |'",
             "vocab.md:3: vocabulary table drift: expected '%s'" % SYNTHETIC_EXPECTED_ROW],
        )

    def test_a_changed_source_term_is_reported_with_the_expected_row_fails_when_marker_text_is_enough(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        changed = text.replace("| `cloud_base_branch`, base branch | Name the branch in the brief. |",
                               "| `cloud_base_branch`, origin branch | Name the branch in the brief. |")
        self.assertEqual(
            tables_mod.vocabulary_findings(changed, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           FORBIDDEN, RETIRED_TOOLS, rel="vocab.md"),
            ["vocab.md:5: vocabulary table drift: "
             "expected '| `cloud_base_branch`, base branch | Name the branch in the brief. |'"],
        )

    def test_an_extra_cell_is_reported_with_the_expected_row_fails_when_a_row_prefix_is_enough(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        changed = text.replace(
            "| `cloud_base_branch`, base branch | Name the branch in the brief. |",
            "| `cloud_base_branch`, base branch | Name the branch in the brief. | extra |",
        )
        self.assertEqual(
            tables_mod.vocabulary_findings(changed, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           FORBIDDEN, RETIRED_TOOLS, rel="vocab.md"),
            ["vocab.md:24: vocabulary table drift: "
             "expected '| `cloud_base_branch`, base branch | Name the branch in the brief. |'"],
        )

    def test_a_trailing_empty_cell_is_reported_with_the_expected_row_fails_when_a_double_pipe_passes(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        expected = PREVIEW_ROW
        changed = text.replace(expected, expected + "|")
        self.assertEqual(
            tables_mod.vocabulary_findings(changed, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           FORBIDDEN, RETIRED_TOOLS, rel="vocab.md"),
            ["vocab.md:19: vocabulary table drift: expected '%s'" % expected],
        )

    def test_a_removed_checkout_row_is_reported_at_the_header_fails_when_a_dropped_row_passes(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        row = "| ask the user (`AskQuestion`) | The host's question tool if it has one, otherwise a short question in the reply. |"
        changed = text.replace(row + "\n", "")
        self.assertEqual(
            tables_mod.vocabulary_findings(changed, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           FORBIDDEN, RETIRED_TOOLS, rel="vocab.md"),
            ["vocab.md:5: vocabulary table drift: expected '%s'" % row],
        )

    def test_a_reversed_model_selection_instruction_is_reported_fails_when_the_prefix_is_enough(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        changed = text.replace("with no `modelSelection`", "with `modelSelection`")
        expected = THREAD_ROW
        self.assertEqual(
            tables_mod.vocabulary_findings(changed, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           FORBIDDEN, RETIRED_TOOLS, rel="vocab.md"),
            ["vocab.md:29: vocabulary table drift: expected '%s'" % expected],
        )

    def test_a_removed_forbidden_pattern_names_its_stale_coverage_fails_when_removed_patterns_are_silent(self):
        root = self._vocabulary_checkout()
        live = [entry for entry in tables_mod.FORBIDDEN if entry[0] != r"cloud_base_branch"]
        with mock.patch.object(tables_mod, "FORBIDDEN", live):
            findings = tables_mod.vocabulary_table_findings(root)
        row = "| `cloud_base_branch`, base branch | Name the branch in the brief. |"
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary coverage lists forbidden pattern "
            "'cloud_base_branch' that FORBIDDEN no longer holds: covered row '%s'" % row,
        ])

    def test_a_new_forbidden_pattern_is_named_with_a_row_template_fails_when_new_patterns_are_silent(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        live = list(FORBIDDEN) + [("brand_new_pattern", "reason")]
        self.assertEqual(
            tables_mod.vocabulary_findings(text, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           live, RETIRED_TOOLS, rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row for forbidden pattern 'brand_new_pattern': "
             "add a row like '| <pstack says: brand_new_pattern> | <In T3> |'"],
        )

    def test_a_removed_retired_alias_sharing_a_replacement_is_reported_fails_when_aliases_are_not_pinned(self):
        root = self._vocabulary_checkout()
        reduced = {name: value for name, value in tables_mod.RETIRED_TOOLS.items() if name != "preview_click"}
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", reduced):
            findings = tables_mod.vocabulary_table_findings(root)
        row = PREVIEW_ROW
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary coverage lists retired alias "
            "'preview_click' that RETIRED_TOOLS no longer holds: expected no coverage; "
            "covered replacement 'preview_act with action': covered row '%s'" % row,
        ])

    def test_an_added_retired_alias_sharing_a_replacement_is_named_with_a_row_template_fails_when_aliases_are_not_pinned(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["preview_new"] = "preview_act with action"
        self.assertEqual(
            tables_mod.vocabulary_findings(text, tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROWS,
                                           FORBIDDEN, tools, rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row for retired alias 'preview_new' "
             "('preview_act with action'): add a row like "
             "'| <pstack says: preview_new> | <In T3: preview_act with action> |'"],
        )

    def test_a_renamed_retired_alias_reports_the_new_name_and_the_stale_row_fails_when_a_rename_is_silent(self):
        root = self._vocabulary_checkout()
        tools = {name: value for name, value in tables_mod.RETIRED_TOOLS.items() if name != "preview_click"}
        tools["preview_tap"] = "preview_act with action"
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", tools):
            findings = tables_mod.vocabulary_table_findings(root)
        row = PREVIEW_ROW
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary covers no row for retired alias "
            "'preview_tap' ('preview_act with action'): add a row like "
            "'| <pstack says: preview_tap> | <In T3: preview_act with action> |'",
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary coverage lists retired alias "
            "'preview_click' that RETIRED_TOOLS no longer holds: expected no coverage; "
            "covered replacement 'preview_act with action': covered row '%s'" % row,
        ])

    def test_a_changed_retired_replacement_is_reported_fails_when_a_repointed_alias_is_silent(self):
        root = self._vocabulary_checkout()
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["t3_queue_list"] = "t3_queue with other action"
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", tools):
            findings = tables_mod.vocabulary_table_findings(root)
        row = QUEUE_ROW
        new_row = "| queue of runs, pending request | `t3_queue` with other `action`; `t3_pending_request` with `action`. |"
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary covers no row for retired alias "
            "'t3_queue_list' with replacement 't3_queue with other action': "
            "the coverage was written for 't3_queue with action': "
            "expected a row for 't3_queue with other action', currently covered by '%s'" % row,
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary row for retired alias 't3_queue_read' "
            "with replacement 't3_queue with action' does not name it: covered row '%s'" % new_row,
            "t3/added/pstack-runtime/vocabulary.md:28: vocabulary table drift: expected '%s'" % new_row,
        ])

    def test_a_changed_update_scheduled_task_replacement_is_reported_for_that_alias_fails_when_a_repointed_alias_is_silent(self):
        root = self._vocabulary_checkout()
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["update_scheduled_task"] = "schedule_task with another id"
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", tools):
            findings = tables_mod.vocabulary_table_findings(root)
        row = SCHEDULE_ROW
        new_row = ("| `/loop`, hourly tick, automation, scheduled wakeup | Use `schedule_task` "
                   "to create a schedule. To update one, use `schedule_task` with another `id`. "
                   "See [Scheduling](SKILL.md#scheduling). |")
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary covers no row for retired alias "
            "'update_scheduled_task' with replacement 'schedule_task with another id': "
            "the coverage was written for 'schedule_task with scheduledTaskId': "
            "expected a row for 'schedule_task with another id', currently covered by '%s'" % row,
            "t3/added/pstack-runtime/vocabulary.md:16: vocabulary table drift: expected '%s'" % new_row,
        ])

    def test_a_reworded_thread_configuration_replacement_with_a_matching_registry_fails_when_the_document_is_untouched(self):
        root = self._vocabulary_checkout()
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["t3_thread_configuration"] = "t3_thread_configure with modelSelection"
        rows = dict(tables_mod.RETIRED_ROWS)
        rows["t3_thread_configuration"] = "t3_thread_configure with modelSelection"
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", tools):
            findings = tables_mod.vocabulary_table_findings(root, retired_rows=rows)
        expected = ("| thread fork, merge back, transfer status, read thread configuration | Use "
                    "`t3_thread_transfer` with `action` (`fork`, `merge_back`, or `status`). "
                    "Read the configuration with `t3_thread_configure` with `modelSelection`. |")
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:29: vocabulary table drift: expected '%s'" % expected,
        ])

    def test_a_reworded_update_scheduled_task_replacement_with_a_matching_registry_fails_when_the_document_is_untouched(self):
        root = self._vocabulary_checkout()
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["update_scheduled_task"] = "id"
        rows = dict(tables_mod.RETIRED_ROWS)
        rows["update_scheduled_task"] = "id"
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", tools):
            findings = tables_mod.vocabulary_table_findings(root, retired_rows=rows)
        expected = ("| `/loop`, hourly tick, automation, scheduled wakeup | Use `schedule_task` "
                    "to create a schedule. To update one, use `id`. See [Scheduling](SKILL.md#scheduling). |")
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:16: vocabulary table drift: expected '%s'" % expected,
        ])

    def test_a_missing_vocabulary_table_is_reported_in_a_full_checkout_but_quiet_in_a_minimal_one(self):
        root = self._full_checkout()
        expected = tables_mod.expected_vocabulary_rows(
            tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROW_SLOTS, FORBIDDEN, RETIRED_TOOLS)
        self.assertEqual(
            tables_mod.vocabulary_table_findings(root),
            ["t3/added/pstack-runtime/vocabulary.md:1: vocabulary table is missing: expected '%s'" % row
             for row in expected],
        )
        self.assertEqual(tables_mod.vocabulary_table_findings(self._directory()), [])

    def test_the_checkout_vocabulary_table_covers_code_fails_when_a_doc_row_is_dropped(self):
        self.assertEqual(check.vocabulary_table_findings(ROOT), [])

    def test_a_paired_repoint_to_an_existing_replacement_leaves_the_document_stale(self):
        root = self._vocabulary_checkout()
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["t3_thread_configuration"] = "t3_thread_transfer with action"
        rows = dict(tables_mod.RETIRED_ROWS)
        rows["t3_thread_configuration"] = "t3_thread_transfer with action"
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", tools):
            findings = tables_mod.vocabulary_table_findings(root, retired_rows=rows)
        expected = ("| thread fork, merge back, transfer status, read thread configuration | Use "
                    "`t3_thread_transfer` with `action` (`fork`, `merge_back`, or `status`). "
                    "Read the configuration with `t3_thread_transfer` with `action`. |")
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:29: vocabulary table drift: expected '%s'" % expected,
        ])


if __name__ == "__main__":
    unittest.main()
