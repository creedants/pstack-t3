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
    DISPLAY,
    WAIVER_STEMS,
    check,
    synthetic_waivers,
    tables_mod,
    waiver_row,
    waiver_text,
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


class WaiverTableTest(unittest.TestCase):
    def _directory(self):
        return helpers.make_directory(self.addCleanup)

    def _full_checkout(self):
        return helpers.full_checkout(self.addCleanup)

    def test_a_missing_playbook_row_is_reported_with_the_exact_expected_row_fails_when_a_dropped_row_passes(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS if stem != "feature"]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), synthetic_waivers(), rel="rules.md"),
            ["rules.md:3: waiver table drift: expected '| Feature | Arena | How, Arena |'"],
        )

    def test_a_reworded_waiver_cell_is_reported_at_its_line_fails_when_cell_text_is_trusted(self):
        rows = [waiver_row("feature", retry="How")] + [waiver_row(stem) for stem in WAIVER_STEMS if stem != "feature"]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), synthetic_waivers(), rel="rules.md"),
            ["rules.md:5: waiver table drift: expected '| Feature | Arena | How, Arena |'"],
        )

    def test_an_unknown_playbook_row_is_reported_fails_when_extra_rows_are_ignored(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        rows.append("| Demolition | Arena | How, Arena |")
        findings = tables_mod.waiver_findings(waiver_text(rows), synthetic_waivers(), rel="rules.md")
        self.assertEqual(findings, ["rules.md:12: waiver table drift: unexpected row: | Demolition | Arena | How, Arena |"])

    def test_a_matching_table_reports_nothing_fails_when_a_correct_cell_is_flagged(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(tables_mod.waiver_findings(waiver_text(rows), synthetic_waivers(), rel="rules.md"), [])

    def test_a_new_playbook_stem_is_reported_with_its_expected_row_fails_when_code_waivers_are_ignored(self):
        waivers = dict(synthetic_waivers())
        waivers[("demolition", "first")] = ("Arena",)
        waivers[("demolition", "fix")] = ("How", "Arena")
        waivers[("demolition", "bounce")] = ("How", "Arena")
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), waivers, rel="rules.md"),
            ["rules.md:3: waiver table drift: expected '| Demolition | Arena | How, Arena |'"],
        )

    def test_a_bounce_only_change_is_reported_with_the_expected_row_fails_when_fix_and_bounce_diverge_quietly(self):
        waivers = dict(synthetic_waivers())
        waivers[("feature", "bounce")] = ("How",)
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), waivers, rel="rules.md"),
            ["rules.md:3: waiver table drift: playbook 'Feature' fix and bounce differ: "
             "fix 'How, Arena' bounce 'How': expected '| Feature | Arena | How, Arena |'"],
        )

    def test_a_deleted_bounce_entry_is_reported_with_the_expected_row_fails_when_a_missing_key_means_no_waivers(self):
        waivers = dict(synthetic_waivers())
        del waivers[("feature", "bounce")]
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), waivers, rel="rules.md"),
            ["rules.md:3: waiver table drift: playbook 'Feature' fix and bounce differ: "
             "fix 'How, Arena' bounce 'none': expected '| Feature | Arena | How, Arena |'"],
        )

    def test_a_duplicate_playbook_row_is_reported_fails_when_duplicates_are_merged(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append(waiver_row("feature"))
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), synthetic_waivers(), rel="rules.md"),
            ["rules.md:11: waiver table duplicate row for 'Feature': "
             "expected '| Feature | Arena | How, Arena |'"],
        )

    def test_a_swapped_header_is_reported_fails_when_column_order_is_assumed(self):
        text = "\n".join(["# Rules", "", "| Playbook | `fix` and `bounce` | `first` |",
                          "| --- | --- | --- |"] + [waiver_row(stem) for stem in WAIVER_STEMS]
                         + ["| Every other playbook | none | none |"]) + "\n"
        self.assertEqual(
            tables_mod.waiver_findings(text, synthetic_waivers(), rel="rules.md"),
            ["rules.md:3: waiver table header drift: expected '| Playbook | `first` | `fix` and `bounce` |'"],
        )

    def test_an_unknown_attempt_key_is_reported_fails_when_attempts_are_unchecked(self):
        waivers = dict(synthetic_waivers())
        waivers[("feature", "appeal")] = ("Arena",)
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), waivers, rel="rules.md"),
            ["rules.md:3: waiver table drift: unknown attempt 'appeal' for playbook 'feature': "
             "expected '| Feature | Arena | How, Arena |'"],
        )

    def test_a_removed_code_entry_names_the_unexpected_doc_row_fails_when_a_missing_key_raises(self):
        waivers = {(stem, attempt): value for (stem, attempt), value in synthetic_waivers().items()
                   if stem != "hillclimb"}
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), waivers, rel="rules.md"),
            ["rules.md:9: waiver table drift: unexpected row: | Hillclimb | Arena | How, Arena |"],
        )

    def test_a_duplicate_unknown_playbook_names_the_three_column_template_fails_when_duplicates_reuse_a_row(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        rows.append("| Demolition | Arena | How, Arena |")
        rows.append("| Demolition | Arena | How, Arena |")
        self.assertEqual(
            tables_mod.waiver_findings(waiver_text(rows), synthetic_waivers(), rel="rules.md"),
            ["rules.md:13: waiver table duplicate row for 'Demolition': "
             "expected '| <playbook> | <first steps> | <fix and bounce steps> |'",
             "rules.md:12: waiver table drift: unexpected row: | Demolition | Arena | How, Arena |",
             "rules.md:13: waiver table drift: unexpected row: | Demolition | Arena | How, Arena |"],
        )

    def test_a_fenced_waiver_table_is_reported_as_missing_fails_when_fenced_tables_are_trusted(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        body = waiver_text(rows)
        fenced = body.replace("| Playbook | `first` | `fix` and `bounce` |",
                              "```\n| Playbook | `first` | `fix` and `bounce` |") + "```\n"
        expected = ["rules.md:1: waiver table is missing: expected '%s'" % row
                    for row in tables_mod.waiver_expected_rows(synthetic_waivers())]
        self.assertEqual(
            tables_mod.waiver_findings(fenced, synthetic_waivers(), rel="rules.md"),
            expected,
        )

    def test_a_two_cell_separator_is_reported_with_the_separator_diagnostic_fails_when_separators_are_unchecked(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        text = waiver_text(rows).replace("| --- | --- | --- |", "| --- | --- |", 1)
        self.assertEqual(
            tables_mod.waiver_findings(text, synthetic_waivers(), rel="rules.md"),
            ["rules.md:3: waiver table separator has 2 cells, header has 3: "
             "expected '| Playbook | `first` | `fix` and `bounce` |'"],
        )

    def test_an_unexpected_playbook_row_without_outer_pipes_is_reported_fails_when_pipes_are_required(self):
        waivers = {(stem, attempt): value for (stem, attempt), value in synthetic_waivers().items()
                   if stem != "feature"}
        rows = [waiver_row(stem) for stem in WAIVER_STEMS if stem != "feature"]
        rows.append("| Every other playbook | none | none |")
        text = waiver_text(rows) + "Feature | none | none\n"
        self.assertEqual(
            tables_mod.waiver_findings(text, waivers, rel="rules.md"),
            ["rules.md:11: waiver table drift: unexpected row: Feature | none | none"],
        )

    def test_a_missing_waiver_table_is_reported_in_a_full_checkout_but_quiet_in_a_minimal_one(self):
        waivers = synthetic_waivers()
        expected = ["docs/light-mode/rules.md:1: waiver table is missing: expected '%s'" % row
                    for row in tables_mod.waiver_expected_rows(waivers)]
        self.assertEqual(tables_mod.waiver_table_findings(self._full_checkout(), waivers=waivers), expected)
        self.assertEqual(tables_mod.waiver_table_findings(self._directory(), waivers=waivers), [])
        docs_only = self._directory()
        (docs_only / "docs").mkdir()
        self.assertEqual(tables_mod.waiver_table_findings(docs_only, waivers=waivers), [])

    def test_both_missing_tables_are_reported_without_a_generated_witness_fails_when_the_witness_decides(self):
        root = self._full_checkout()
        waivers = synthetic_waivers()
        rules = root / tables_mod.WAIVER_RULES_REL
        rules.parent.mkdir(parents=True, exist_ok=True)
        rules.write_text(waiver_text([waiver_row(stem) for stem in WAIVER_STEMS]
                                     + ["| Every other playbook | none | none |"]))
        vocabulary = root / tables_mod.VOCABULARY_REL
        vocabulary.parent.mkdir(parents=True, exist_ok=True)
        vocabulary.write_text((ROOT / tables_mod.VOCABULARY_REL).read_text(encoding="utf-8"))
        (root / "skills" / "pstack-runtime").mkdir(parents=True)
        witness = root / "skills" / "pstack-runtime" / "SKILL.md"
        witness.write_text("# witness\n")
        self.assertEqual(tables_mod.waiver_table_findings(root, waivers=waivers), [])
        self.assertEqual(tables_mod.vocabulary_table_findings(root), [])
        rules.unlink()
        vocabulary.unlink()
        witness.unlink()
        self.assertEqual(
            tables_mod.waiver_table_findings(root, waivers=waivers),
            ["docs/light-mode/rules.md:1: waiver table is missing: expected '%s'" % row
             for row in tables_mod.waiver_expected_rows(waivers)],
        )
        self.assertEqual(
            tables_mod.vocabulary_table_findings(root),
            ["t3/added/pstack-runtime/vocabulary.md:1: vocabulary table is missing: expected '%s'" % row
             for row in tables_mod.expected_vocabulary_rows(
                 tables_mod.FORBIDDEN_ROWS, tables_mod.RETIRED_ROW_SLOTS,
                 tables_mod.FORBIDDEN, tables_mod.RETIRED_TOOLS)],
        )

    def test_a_source_checkout_reports_a_missing_waiver_table_without_generated_witnesses_fails_when_the_witness_decides(self):
        root = self._full_checkout()
        self.assertFalse((root / "skills").exists())
        waivers = synthetic_waivers()
        self.assertEqual(
            tables_mod.waiver_table_findings(root, waivers=waivers),
            ["docs/light-mode/rules.md:1: waiver table is missing: expected '%s'" % row
             for row in tables_mod.waiver_expected_rows(waivers)],
        )

    def test_checker_attempt_names_match_roles_attempt_names(self):
        import importlib.util

        from tests.check_tests.support import ROOT

        spec = importlib.util.spec_from_file_location("pstack_base", ROOT / "t3/scripts/_roles/base.py")
        base = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(base)
        self.assertEqual(tables_mod.WAIVER_ATTEMPTS, tuple(base.ATTEMPTS))

    def test_the_checkout_waiver_table_matches_light_waivers_fails_when_the_doc_drifts(self):
        from tests.check_tests.support import ROOT

        self.assertEqual(check.waiver_table_findings(ROOT), [])

    def test_display_names_cover_every_known_stem_fails_when_a_stem_has_no_display_name(self):
        self.assertEqual(sorted(DISPLAY), sorted(WAIVER_STEMS))

    def test_a_table_inside_a_longer_fence_with_a_shorter_marker_is_missing(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        body = waiver_text(rows)
        fenced = "````\n```\n" + body + "````\n"
        expected = ["rules.md:1: waiver table is missing: expected '%s'" % row
                    for row in tables_mod.waiver_expected_rows(synthetic_waivers())]
        self.assertEqual(
            tables_mod.waiver_findings(fenced, synthetic_waivers(), rel="rules.md"),
            expected,
        )

    def test_a_duplicate_waiver_row_without_outer_pipes_and_an_extra_cell_is_reported(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        text = waiver_text(rows) + "Feature | none | none | ignored\n"
        self.assertEqual(
            tables_mod.waiver_findings(text, synthetic_waivers(), rel="rules.md"),
            ["rules.md:12: waiver table duplicate row for 'Feature': "
             "expected '| Feature | Arena | How, Arena |'"],
        )


if __name__ == "__main__":
    unittest.main()
