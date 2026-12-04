from tests import check_tables_helpers as helpers
from tests.check_tables_helpers import (
    COVERAGES,
    RETIRED,
    check,
    mock,
    tables_mod,
    vocabulary_text,
)

import os
import unittest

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


class VocabularyTableTest(unittest.TestCase):
    def _directory(self):
        return helpers.make_directory(self.addCleanup)

    def _full_checkout(self):
        return helpers.full_checkout(self.addCleanup)

    def _vocabulary_checkout(self):
        return helpers.vocabulary_checkout(self.addCleanup)

    def test_a_missing_marker_is_reported_with_the_exact_expected_row_fails_when_coverage_is_assumed(self):
        self.assertEqual(
            tables_mod.check_vocabulary_table(vocabulary_text([]), COVERAGES, RETIRED, rel="vocab.md"),
            ["vocab.md:3: vocabulary covers no row holding 'marker-one' for forbidden pattern 'PATTERN': "
             "expected '| pstack | marker-one and more |'"],
        )

    def test_a_missing_replacement_is_reported_with_the_exact_expected_row_fails_when_a_retired_tool_is_undocumented(self):
        coverages = [("PATTERN", ("tool one",), "| pstack | tool one with action |")]
        retired = [("tool two", "tool two with action", "| pstack | tool two with action |")]
        self.assertEqual(
            tables_mod.check_vocabulary_table(vocabulary_text([]), coverages, retired, rel="vocab.md"),
            ["vocab.md:3: vocabulary covers no row holding 'tool two with action' "
             "for retired alias 'tool two': expected '| pstack | tool two with action |'"],
        )

    def test_a_covered_table_reports_nothing_fails_when_a_present_marker_is_missed(self):
        text = vocabulary_text(["| pstack | marker-one and more |"])
        self.assertEqual(tables_mod.check_vocabulary_table(text, COVERAGES, RETIRED, rel="vocab.md"), [])

    def test_every_forbidden_pattern_has_a_markers_entry_fails_when_a_new_pattern_ships_without_coverage(self):
        from _check.vocabulary import FORBIDDEN

        uncovered = [pattern for pattern, _reason in FORBIDDEN
                     if not [entry for entry in tables_mod.forbidden_coverages() if entry[0] == pattern and entry[1]]]
        self.assertEqual(uncovered, [])

    def test_every_live_retired_alias_has_an_expected_row_fails_when_a_new_alias_ships_without_a_row(self):
        missing = sorted(alias for alias, _replacement, expected in tables_mod.retired_coverages()
                         if not expected)
        self.assertEqual(missing, [])

    def test_a_new_retired_replacement_is_named_when_its_row_is_missing(self):
        retired = tables_mod.retired_coverages({"t3_thread_archive": "t3_thread_archive with action"})
        self.assertEqual(retired, [("t3_thread_archive", "t3_thread_archive with action", "")])
        self.assertEqual(
            tables_mod.check_vocabulary_table(vocabulary_text([]), [], retired, rel="vocab.md"),
            ["vocab.md:3: vocabulary covers no row for retired alias 't3_thread_archive' "
             "('t3_thread_archive with action'): add a row like "
             "'| <pstack says: t3_thread_archive> | <In T3: t3_thread_archive with action> |'"],
        )

    def test_a_changed_source_term_is_reported_with_the_expected_row_fails_when_marker_text_is_enough(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        changed = text.replace("| `cloud_base_branch`, base branch | Name the branch in the brief. |",
                               "| `cloud_base_branch`, origin branch | Name the branch in the brief. |")
        self.assertEqual(
            tables_mod.check_vocabulary_table(changed, tables_mod.forbidden_coverages(),
                                              tables_mod.retired_coverages(), rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row holding 'Name the branch in the brief' "
             "for forbidden pattern 'cloud_base_branch': "
             "expected '| `cloud_base_branch`, base branch | Name the branch in the brief. |'"],
        )

    def test_an_extra_cell_is_reported_with_the_expected_row_fails_when_a_row_prefix_is_enough(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        changed = text.replace(
            "| `cloud_base_branch`, base branch | Name the branch in the brief. |",
            "| `cloud_base_branch`, base branch | Name the branch in the brief. | extra |",
        )
        self.assertEqual(
            tables_mod.check_vocabulary_table(changed, tables_mod.forbidden_coverages(),
                                              tables_mod.retired_coverages(), rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row holding 'Name the branch in the brief' "
             "for forbidden pattern 'cloud_base_branch': "
             "expected '| `cloud_base_branch`, base branch | Name the branch in the brief. |'"],
        )

    def test_a_reversed_model_selection_instruction_is_reported_fails_when_the_prefix_is_enough(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        changed = text.replace("omit `modelSelection`", "supply `modelSelection`")
        expected = ("| thread fork, merge back, transfer status, read thread configuration | "
                    "Use `t3_thread_transfer` with `fork`, `merge_back`, or `status`. "
                    "Read the configuration with `t3_thread_configure` and omit `modelSelection`. |")
        self.assertEqual(
            tables_mod.check_vocabulary_table(changed, tables_mod.forbidden_coverages(),
                                              tables_mod.retired_coverages(), rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row holding 't3_thread_configure with no modelSelection' "
             f"for retired alias 't3_thread_configuration': expected '{expected}'"],
        )

    def test_a_removed_forbidden_pattern_names_its_stale_coverage_fails_when_removed_patterns_are_silent(self):
        root = self._vocabulary_checkout()
        live = [entry for entry in tables_mod.FORBIDDEN if entry[0] != r"cloud_base_branch"]
        with mock.patch.object(tables_mod, "FORBIDDEN", live):
            findings = tables_mod.vocabulary_table_findings(root)
        row = "| `cloud_base_branch`, base branch | Name the branch in the brief. |"
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary coverage lists forbidden pattern "
            f"'cloud_base_branch' that FORBIDDEN no longer holds: expected no coverage; covered row '{row}'",
        ])

    def test_a_new_forbidden_pattern_is_named_with_a_row_template_fails_when_new_patterns_are_silent(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        coverages = tables_mod.forbidden_coverages() + [("brand_new_pattern", (), "")]
        self.assertEqual(
            tables_mod.check_vocabulary_table(text, coverages, tables_mod.retired_coverages(), rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row for forbidden pattern 'brand_new_pattern': "
             "add a markers entry and a row like '| <pstack says: brand_new_pattern> | <In T3> |'"],
        )

    def test_a_removed_retired_alias_sharing_a_replacement_is_reported_fails_when_aliases_are_not_pinned(self):
        root = self._vocabulary_checkout()
        reduced = {name: value for name, value in tables_mod.RETIRED_TOOLS.items() if name != "preview_click"}
        with mock.patch.object(tables_mod, "RETIRED_TOOLS", reduced):
            findings = tables_mod.vocabulary_table_findings(root)
        row = tables_mod.RETIRED_ROWS["preview_click"]
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:5: vocabulary coverage lists retired alias "
            f"'preview_click' that RETIRED_TOOLS no longer holds: expected no coverage; covered row '{row}'",
        ])

    def test_an_added_retired_alias_sharing_a_replacement_is_named_with_a_row_template_fails_when_aliases_are_not_pinned(self):
        text = (ROOT / "t3/added/pstack-runtime/vocabulary.md").read_text(encoding="utf-8")
        tools = dict(tables_mod.RETIRED_TOOLS)
        tools["preview_new"] = "preview_act with action"
        self.assertEqual(
            tables_mod.check_vocabulary_table(text, tables_mod.forbidden_coverages(),
                                              tables_mod.retired_coverages(tools), rel="vocab.md"),
            ["vocab.md:5: vocabulary covers no row for retired alias 'preview_new' "
             "('preview_act with action'): add a row like "
             "'| <pstack says: preview_new> | <In T3: preview_act with action> |'"],
        )

    def test_a_missing_vocabulary_table_is_reported_in_a_full_checkout_but_quiet_in_a_minimal_one(self):
        coverages = [("PATTERN", ("marker-one",), "| pstack | marker-one and more |")]
        retired = [("tool one", "tool one with action", "| pstack | tool one with action |")]
        root = self._full_checkout()
        findings = tables_mod.vocabulary_table_findings(root, coverages=coverages, retired_rows=retired)
        self.assertEqual(findings, [
            "t3/added/pstack-runtime/vocabulary.md:1: vocabulary covers no row holding 'marker-one' "
            "for forbidden pattern 'PATTERN': expected '| pstack | marker-one and more |'",
            "t3/added/pstack-runtime/vocabulary.md:1: vocabulary covers no row holding 'tool one with action' "
            "for retired alias 'tool one': expected '| pstack | tool one with action |'",
        ])
        self.assertEqual(tables_mod.vocabulary_table_findings(self._directory()), [])

    def test_the_checkout_vocabulary_table_covers_code_fails_when_a_doc_row_is_dropped(self):
        self.assertEqual(check.vocabulary_table_findings(ROOT), [])


if __name__ == "__main__":
    unittest.main()
