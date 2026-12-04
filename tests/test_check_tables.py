if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import sys
import tempfile
import unittest
from pathlib import Path

import tests.check_tests.support as _support

sys.path.insert(0, str(Path(_support.__file__).resolve().parents[2] / "scripts"))

import os

from _check import tables as tables_mod
from _check.vocabulary import FORBIDDEN, RETIRED_TOOLS
from tests.check_tests.support import ROOT, check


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


WAIVER_STEMS = ("feature", "bug-fix", "refactoring", "perf-issue", "hillclimb", "authoring-a-skill")
DISPLAY = {"feature": "Feature", "bug-fix": "Bug fix", "refactoring": "Refactoring",
           "perf-issue": "Perf issue", "hillclimb": "Hillclimb", "authoring-a-skill": "Authoring a skill"}


def synthetic_waivers():
    return {(stem, attempt): (("Arena",) if attempt == "first" else ("How", "Arena"))
            for stem in WAIVER_STEMS for attempt in ("first", "fix", "bounce")}


def waiver_text(rows):
    return "\n".join(["# Rules", "", "| Playbook | `first` | `fix` and `bounce` |",
                      "| --- | --- | --- |"] + rows) + "\n"


def waiver_row(stem, first="Arena", retry="How, Arena"):
    return f"| {DISPLAY[stem]} | {first} | {retry} |"


COVERAGES = [("PATTERN", ("marker-one",), "| pstack | marker-one and more |")]
RETIRED = {"tool one with action": "| pstack | tool one with action |"}


def vocabulary_text(rows):
    return "\n".join(["# Vocabulary", "", "| pstack says | In T3 |",
                      "| --- | --- |", "| pstack | tool one with action |"] + rows) + "\n"


class WaiverTableTest(unittest.TestCase):
    def _directory(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def test_a_missing_playbook_row_is_reported_with_the_exact_expected_row_fails_when_a_dropped_row_passes(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS if stem != "feature"]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.check_waiver_table(waiver_text(rows), synthetic_waivers(), rel="rules.md"),
            ["rules.md:3: waiver table drift: expected '| Feature | Arena | How, Arena |'"],
        )

    def test_a_reworded_waiver_cell_is_reported_at_its_line_fails_when_cell_text_is_trusted(self):
        rows = [waiver_row("feature", retry="How")] + [waiver_row(stem) for stem in WAIVER_STEMS if stem != "feature"]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(
            tables_mod.check_waiver_table(waiver_text(rows), synthetic_waivers(), rel="rules.md"),
            ["rules.md:5: waiver table drift: expected '| Feature | Arena | How, Arena |'"],
        )

    def test_an_unknown_playbook_row_is_reported_fails_when_extra_rows_are_ignored(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        rows.append("| Demolition | Arena | How, Arena |")
        findings = tables_mod.check_waiver_table(waiver_text(rows), synthetic_waivers(), rel="rules.md")
        self.assertEqual(findings, ["rules.md:12: waiver table drift: unexpected row: | Demolition | Arena | How, Arena |"])

    def test_a_matching_table_reports_nothing_fails_when_a_correct_cell_is_flagged(self):
        rows = [waiver_row(stem) for stem in WAIVER_STEMS]
        rows.append("| Every other playbook | none | none |")
        self.assertEqual(tables_mod.check_waiver_table(waiver_text(rows), synthetic_waivers(), rel="rules.md"), [])

    def test_the_checkout_waiver_table_matches_light_waivers_fails_when_the_doc_drifts(self):
        self.assertEqual(check.waiver_table_findings(ROOT), [])


class VocabularyTableTest(unittest.TestCase):
    def test_a_missing_marker_is_reported_with_the_exact_expected_row_fails_when_coverage_is_assumed(self):
        self.assertEqual(
            tables_mod.check_vocabulary_table(vocabulary_text([]), COVERAGES, RETIRED, rel="vocab.md"),
            ["vocab.md:3: vocabulary covers no row holding 'marker-one': expected '| pstack | marker-one and more |'"],
        )

    def test_a_missing_replacement_is_reported_with_the_exact_expected_row_fails_when_a_retired_tool_is_undocumented(self):
        coverages = [("PATTERN", ("tool one",), "| pstack | tool one with action |")]
        retired = {"tool two with action": "| pstack | tool two with action |"}
        self.assertEqual(
            tables_mod.check_vocabulary_table(vocabulary_text([]), coverages, retired, rel="vocab.md"),
            ["vocab.md:3: vocabulary covers no row holding 'tool two with action': expected '| pstack | tool two with action |'"],
        )

    def test_a_covered_table_reports_nothing_fails_when_a_present_marker_is_missed(self):
        coverages = [("PATTERN", ("marker-one",), "| pstack | marker-one and more |")]
        text = vocabulary_text(["| pstack | marker-one and more |"])
        self.assertEqual(tables_mod.check_vocabulary_table(text, coverages, RETIRED, rel="vocab.md"), [])

    def test_every_forbidden_pattern_has_a_markers_entry_fails_when_a_new_pattern_ships_without_coverage(self):
        uncovered = [pattern for pattern, _reason in FORBIDDEN
                     if not [entry for entry in tables_mod.forbidden_coverages() if entry[0] == pattern and entry[1]]]
        self.assertEqual(uncovered, [])

    def test_every_retired_replacement_has_an_expected_row_fails_when_a_new_retired_tool_ships_without_coverage(self):
        missing = sorted(set(RETIRED_TOOLS.values()) - set(tables_mod.RETIRED_ROWS))
        self.assertEqual(missing, [])

    def test_the_checkout_vocabulary_table_covers_code_fails_when_a_doc_row_is_dropped(self):
        self.assertEqual(check.vocabulary_table_findings(ROOT), [])


class SensitiveScanTest(unittest.TestCase):
    def _directory(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def _write(self, root, name, *lines):
        path = root / name
        path.write_text("\n".join(lines) + "\n")
        return path

    def test_a_thread_id_line_is_reported_fails_when_thread_ids_are_unscanned(self):
        root = self._directory()
        self._write(root, "notes.md", "first line",
                    "see mcp:11111111-2222-3333-4444-555555555555 for context")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a thread id"])

    def test_a_launch_id_line_is_reported_fails_when_launch_ids_are_unscanned(self):
        root = self._directory()
        self._write(root, "notes.md", "thread mcp:launch:" + "ab12" * 16 + " leaked")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])

    def test_a_bearer_token_line_is_reported_fails_when_tokens_are_unscanned(self):
        root = self._directory()
        self._write(root, "notes.md", "Authorization: Bearer synthetic-token-0123456789abcdef")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_a_ghp_token_line_is_reported_fails_when_machine_tokens_are_unscanned(self):
        root = self._directory()
        self._write(root, "notes.md", "token ghp_synthetic0123456789abcdef01234567 here")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_an_sk_token_line_is_reported_fails_when_secret_keys_are_unscanned(self):
        root = self._directory()
        self._write(root, "notes.md", "key sk-synthetic0123456789abcdef here")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_a_catalog_snapshot_line_is_reported_fails_when_snapshots_are_unscanned(self):
        root = self._directory()
        self._write(root, "notes.md", '{"parentThreadId": "fixture",', ' "providers": []}')
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a catalog snapshot"])

    def test_placeholders_and_example_ids_are_quiet_fails_when_placeholders_are_reported(self):
        root = self._directory()
        self._write(root, "notes.md",
                    "Authorization: Bearer <key>",
                    "see mcp:00000000-0000-4000-8000-000000000001 for context",
                    "token ghp_ here",
                    "key sk- here",
                    "prefix xox here",
                    "id AKIA here",
                    "token ghp_example0123456789abcdef here")
        self.assertEqual(check.sensitive_findings(root), [])

    def test_home_path_findings_reports_a_thread_id_fails_when_the_sensitive_scan_is_not_wired(self):
        root = self._directory()
        self._write(root, "notes.md", "see mcp:11111111-2222-3333-4444-555555555555 for context")
        self.assertIn("notes.md:1: holds a thread id", check.home_path_findings(root))

    def test_every_sensitive_exempt_path_exists_fails_when_an_entry_is_stale(self):
        missing = sorted(rel for rel in check.SENSITIVE_EXEMPT if not (ROOT / rel).is_file())
        self.assertEqual(missing, [])

    def test_every_sensitive_example_id_is_quiet_fails_when_an_example_id_leaks(self):
        root = self._directory()
        self._write(root, "notes.md", "see mcp:00000000-0000-4000-8000-000000000001 for context")
        self.assertEqual(check.sensitive_findings(root), [])


if __name__ == "__main__":
    unittest.main()
