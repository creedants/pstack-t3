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
from tests.check_tables_helpers import check

import json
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


ESCAPED_T = "\\" + "u0054"
ESCAPED_S = "\\" + "u0073"


class SensitiveScanTest(unittest.TestCase):
    def _directory(self):
        return helpers.make_directory(self.addCleanup)

    def _git_checkout(self):
        return helpers.git_checkout(self.addCleanup)

    def test_file_filter_preserves_line_boundaries_and_finding_precedence(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "Authorization:", "Bearer " + "a" * 15,
                           helpers.SYNTHETIC_GHP + " " + helpers.SYNTHETIC_THREAD_ID,
                           "xox" + "b-" + "a" * 10, "AKIA" + "A" * 16)
        self.assertEqual(check.sensitive_findings(root), [
            "notes.md:3: holds a thread id",
            "notes.md:4: holds a credential token",
            "notes.md:5: holds a credential token",
        ])

    def test_a_thread_id_line_is_reported_fails_when_thread_ids_are_unscanned(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "first line",
                           "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a thread id"])

    def test_an_uppercase_thread_id_line_is_reported_fails_when_hex_case_is_assumed(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "see " + helpers.SYNTHETIC_THREAD_ID_UPPER + " for context")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])

    def test_a_launch_id_line_is_reported_fails_when_launch_ids_are_unscanned(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "thread mcp:launch:" + "ab12" * 16 + " leaked")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])

    def test_an_uppercase_launch_id_line_is_reported_fails_when_hex_case_is_assumed(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "thread MCP:LAUNCH:" + "AB12" * 16 + " leaked")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])

    def test_a_bearer_token_line_is_reported_fails_when_tokens_are_unscanned(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", helpers.SYNTHETIC_BEARER)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_a_lowercase_bearer_header_is_reported_fails_when_the_scheme_case_is_assumed(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", helpers.SYNTHETIC_BEARER_LOWER)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_a_bearer_word_without_a_header_is_quiet_fails_when_bearer_alone_is_enough(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "we use Bearer authentication for the API")
        self.assertEqual(check.sensitive_findings(root), [])

    def test_a_ghp_token_line_is_reported_fails_when_machine_tokens_are_unscanned(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", helpers.SYNTHETIC_GHP)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_an_sk_token_line_is_reported_fails_when_secret_keys_are_unscanned(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", helpers.SYNTHETIC_SK)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_an_example_shaped_token_is_reported_fails_when_substrings_are_exempt(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", helpers.SYNTHETIC_GHP_EXAMPLE)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a credential token"])

    def test_a_second_match_on_an_exempt_line_is_reported_fails_when_the_first_match_hides_it(self):
        root = self._directory()
        helpers.write_file(root, "notes.md",
                           "see mcp:00000000-0000-4000-8000-000000000001 then " + helpers.SYNTHETIC_THREAD_ID)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])

    def test_a_catalog_snapshot_line_is_reported_fails_when_snapshots_are_unscanned(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", *helpers.CATALOG_LINES)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a catalog snapshot"])

    def test_an_escaped_parent_key_is_reported_fails_when_key_text_is_matched_literally(self):
        root = self._directory()
        lines = ('{"parent' + ESCAPED_T + 'hreadId": "fixture",', ' "providers": []}')
        parsed = json.loads("\n".join(lines))
        self.assertIn("parentThreadId", parsed)
        helpers.write_file(root, "notes.md", *lines)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a catalog snapshot"])

    def test_an_escaped_providers_key_is_reported_fails_when_key_text_is_matched_literally(self):
        root = self._directory()
        lines = ('{"parentThreadId": "fixture",', ' "provider' + ESCAPED_S + '": []}')
        parsed = json.loads("\n".join(lines))
        self.assertIn("providers", parsed)
        helpers.write_file(root, "notes.md", *lines)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a catalog snapshot"])

    def test_a_colon_after_a_line_break_is_reported_fails_when_the_providers_key_needs_its_colon_on_the_line(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", *helpers.CATALOG_KEY_THEN_COLON_LINES)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a catalog snapshot"])

    def test_catalog_fields_in_separate_objects_are_quiet_fails_when_key_text_is_enough(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", *helpers.CATALOG_SEPARATE_OBJECTS_LINES)
        self.assertIsInstance(json.loads("\n".join(helpers.CATALOG_SEPARATE_OBJECTS_LINES)), list)
        self.assertEqual(check.sensitive_findings(root), [])

    def test_the_separate_objects_fixture_is_one_valid_document_fails_when_fixtures_are_not_parseable(self):
        parsed = json.loads("\n".join(helpers.CATALOG_SEPARATE_OBJECTS_LINES))
        self.assertIsInstance(parsed, list)
        self.assertEqual(len(parsed), 2)
        self.assertTrue(all(isinstance(item, dict) for item in parsed))

    def test_a_nested_providers_key_does_not_move_the_catalog_line_fails_when_any_providers_key_is_used(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", *helpers.CATALOG_NESTED_OBJECT_LINES)
        self.assertIsInstance(json.loads("\n".join(helpers.CATALOG_NESTED_OBJECT_LINES)), dict)
        self.assertEqual(check.sensitive_findings(root), ["notes.md:3: holds a catalog snapshot"])

    def test_a_nested_providers_key_alone_is_quiet_fails_when_nested_fields_count(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", helpers.CATALOG_NESTED_ONLY_LINE)
        self.assertIsInstance(json.loads(helpers.CATALOG_NESTED_ONLY_LINE), dict)
        self.assertEqual(check.sensitive_findings(root), [])

    def test_a_carriage_return_catalog_reports_the_providers_line_fails_when_only_newlines_count(self):
        root = self._directory()
        (root / "notes.md").write_bytes('{"parentThreadId": "fixture",\r "providers": []}\n'.encode("utf-8"))
        self.assertEqual(check.sensitive_findings(root), ["notes.md:2: holds a catalog snapshot"])

    def test_a_u2028_inside_a_string_does_not_move_the_catalog_line_fails_when_boundaries_disagree(self):
        root = self._directory()
        separator = "\u2028"
        (root / "notes.md").write_text(
            '{"parentThreadId": "fixture", "note": "a' + separator + 'b",\n "providers": []}\n',
            encoding="utf-8")
        self.assertEqual(check.sensitive_findings(root), ["notes.md:3: holds a catalog snapshot"])

    def test_a_scan_without_git_still_reports_the_tree_fails_when_the_tracked_set_decides(self):
        from _check import sensitive as sensitive_mod

        root = self._directory()
        helpers.write_file(root, "notes.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        with mock.patch.object(sensitive_mod.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])

    def test_a_scan_follows_the_given_root_not_the_working_directory_fails_when_cwd_decides(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        previous = os.getcwd()
        os.chdir(str(ROOT))
        try:
            self.assertEqual(check.sensitive_findings(root), ["notes.md:1: holds a thread id"])
        finally:
            os.chdir(previous)

    def test_unrelated_key_mentions_are_quiet_fails_when_quoted_keys_are_enough(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", '"parentThreadId" is documented beside "providers" in this guide')
        self.assertEqual(check.sensitive_findings(root), [])

    def test_placeholders_and_example_ids_are_quiet_fails_when_placeholders_are_reported(self):
        root = self._directory()
        helpers.write_file(root, "notes.md",
                           "Authorization: Bearer <key>",
                           "see mcp:00000000-0000-4000-8000-000000000001 for context",
                           "see mcp:00000000-0000-4000-8000-000000000002 for context",
                           "token ghp_ here",
                           "key sk- here",
                           "prefix xox here",
                           "id AKIA here")
        self.assertEqual(check.sensitive_findings(root), [])

    def test_home_path_findings_reports_a_thread_id_fails_when_the_sensitive_scan_is_not_wired(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        self.assertIn("notes.md:1: holds a thread id", check.home_path_findings(root))

    def test_every_sensitive_exempt_path_exists_fails_when_an_entry_is_stale(self):
        missing = sorted(rel for rel in check.SENSITIVE_EXEMPT if not (ROOT / rel).is_file())
        self.assertEqual(missing, [])

    def test_first_documented_thread_id_is_quiet_fails_when_the_example_is_reported(self):
        root = self._directory()
        helpers.write_file(root, "notes.md", "see mcp:00000000-0000-4000-8000-000000000001 for context")
        self.assertEqual(check.sensitive_findings(root), [])

    def test_a_tracked_checkout_file_is_reported_fails_when_only_untracked_files_are_scanned(self):
        root = self._git_checkout()
        helpers.write_file(root, "leak.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        helpers.git(root, "add", "leak.md")
        helpers.git(root, "-c", "user.name=test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "leak")
        self.assertEqual(check.sensitive_findings(root), ["leak.md:1: holds a thread id"])

    def test_a_staged_but_uncommitted_fixture_is_reported_fails_when_only_commits_are_scanned(self):
        root = self._git_checkout()
        helpers.write_file(root, "leak.md", helpers.SYNTHETIC_BEARER)
        helpers.git(root, "add", "leak.md")
        self.assertEqual(check.sensitive_findings(root), ["leak.md:1: holds a credential token"])

    def test_an_untracked_checkout_file_is_quiet_fails_when_untracked_files_are_scanned(self):
        root = self._git_checkout()
        helpers.write_file(root, "scratch.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        self.assertEqual(check.sensitive_findings(root), [])

    def test_a_symlinked_checkout_root_is_scanned_fails_when_the_repo_path_is_not_resolved(self):
        checkout = self._git_checkout()
        helpers.write_file(checkout, "leak.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        helpers.git(checkout, "add", "leak.md")
        link = self._directory() / "linked"
        link.symlink_to(checkout, target_is_directory=True)
        self.assertEqual(check.sensitive_findings(link), ["leak.md:1: holds a thread id"])

    def test_a_vendor_file_is_quiet_fails_when_vendor_is_scanned(self):
        root = self._git_checkout()
        (root / "vendor").mkdir()
        helpers.write_file(root, "vendor/notes.md", "see " + helpers.SYNTHETIC_THREAD_ID + " for context")
        helpers.git(root, "add", "vendor/notes.md")
        helpers.git(root, "-c", "user.name=test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "vendor")
        self.assertEqual(check.sensitive_findings(root), [])


if __name__ == "__main__":
    unittest.main()
