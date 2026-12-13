if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import tempfile
import unittest
from pathlib import Path

from tests.check_tables_helpers import git, git_checkout
from tests.check_tests.support import ROOT, check, setUpModule


class HomePathTest(unittest.TestCase):
    def _directory(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def test_a_home_directory_path_is_reported_at_its_line_fails_when_the_scan_skips_files(self):
        root = self._directory()
        (root / "notes").mkdir()
        (root / "notes" / "one.md").write_text("first line\nsee /home/someone/notes.md\n")
        self.assertEqual(check.home_path_findings(root), [
            "notes/one.md:2: holds a home directory path",
        ])

    def test_ignored_local_files_are_quiet_but_tracked_and_new_sources_are_checked(self):
        root = git_checkout(self.addCleanup)
        (root / ".gitignore").write_text("local/\ntracked.md\n")
        (root / "local").mkdir()
        for name in ("local/marker", "tracked.md", "new.md"):
            (root / name).write_text("/home/someone/notes.md")
        self.assertEqual(check.home_path_findings(root), [
            "new.md:1: holds a home directory path",
            "tracked.md:1: holds a home directory path",
        ])

    def test_subtree_cannot_read_an_external_link_or_import_an_alias_from_outside(self):
        root = git_checkout(self.addCleanup)
        sub = root / "sub"
        sub.mkdir()
        (root / "outside").write_text("/home/someone/notes.md")
        (sub / "inside").write_text("/home/someone/notes.md")
        (sub / "escape").symlink_to("../outside")
        (root / "alias").symlink_to("sub/inside")
        git(root, "add", ".")
        self.assertEqual(check.home_path_findings(sub), ["inside:1: holds a home directory path"])

    def test_a_vendor_path_is_not_scanned_fails_when_vendor_is_walked(self):
        root = self._directory()
        (root / "vendor" / "p").mkdir(parents=True)
        (root / "vendor" / "p" / "notes.md").write_text("see /home/someone/notes.md\n")
        self.assertEqual(check.home_path_findings(root), [])

    def test_an_allow_listed_scrubber_test_is_not_scanned_fails_when_the_allow_list_is_ignored(self):
        root = self._directory()
        (root / "tests" / "activity_tests").mkdir(parents=True)
        (root / "tests" / "activity_tests" / "test_words.py").write_text("see /home/someone/notes.md\n")
        self.assertEqual(check.home_path_findings(root), [])

    def test_a_tree_without_a_home_directory_path_reports_nothing_fails_when_every_match_is_reported(self):
        root = self._directory()
        (root / "README.md").write_text("# Title\nno machine path here\n")
        self.assertEqual(check.home_path_findings(root), [])

    def test_every_allow_listed_path_exists_in_the_checkout_fails_when_an_entry_is_stale(self):
        missing = sorted(rel for rel in check.HOME_PATH_EXEMPT if not (ROOT / rel).is_file())
        self.assertEqual(missing, [])
