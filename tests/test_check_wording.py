"""Tests for the long dash finder over prose pstack-t3 writes."""

if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import os
import tempfile
import unittest
from pathlib import Path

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

class LongDashTest(unittest.TestCase):
    def _directory(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def _write(self, root, rel, text):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_each_in_scope_file_reports_its_line_fails_when_a_scope_is_missed(self):
        root = self._directory()
        for rel in ("AGENTS.md", "CONTRIBUTING.md", "docs/guide.md", "t3/runtime.md",
                    "t3/setup.md", "t3/added/demo.md", "t3/agents/demo.md"):
            self._write(root, rel, "a \u2014 b\n")
        self.assertEqual(check.long_dash_findings(root), [
            "AGENTS.md:1: holds an em dash (U+2014)",
            "CONTRIBUTING.md:1: holds an em dash (U+2014)",
            "docs/guide.md:1: holds an em dash (U+2014)",
            "t3/added/demo.md:1: holds an em dash (U+2014)",
            "t3/agents/demo.md:1: holds an em dash (U+2014)",
            "t3/runtime.md:1: holds an em dash (U+2014)",
            "t3/setup.md:1: holds an em dash (U+2014)",
        ])

    def test_a_dash_in_added_python_help_text_is_reported_fails_when_only_markdown_is_scanned(self):
        root = self._directory()
        self._write(root, "t3/added/pkg/tool.py", 'HELP = "a \u2014 b"\n')
        self.assertEqual(check.long_dash_findings(root), [
            "t3/added/pkg/tool.py:1: holds an em dash (U+2014)",
        ])

    def test_an_override_vendor_skill_or_changelog_line_is_not_reported_fails_when_upstream_text_is_judged(self):
        root = self._directory()
        self._write(root, "t3/overrides/x/SKILL.md", "a \u2014 b\n")
        self._write(root, "vendor/p/x.md", "a \u2014 b\n")
        self._write(root, "skills/x/SKILL.md", "a \u2014 b\n")
        self._write(root, "docs/changelog/0.1.0.md", "a \u2014 b\n")
        self.assertEqual(check.long_dash_findings(root), [])

    def test_a_dash_in_the_generated_catalog_is_reported_fails_when_the_catalog_is_skipped(self):
        root = self._directory()
        self._write(root, "docs/skills.md", "a \u2014 b\n")
        self.assertEqual(check.long_dash_findings(root), [
            "docs/skills.md:1: holds an em dash (U+2014)",
        ])

    def test_a_numeric_range_en_dash_is_allowed_and_a_word_en_dash_is_reported_fails_when_the_range_rule_is_wrong(self):
        root = self._directory()
        self._write(root, "t3/runtime.md", "range 1\u20134 ok\n1\u2013b\na\u20134\n1\u20134 and a\u2013b\n")
        self.assertEqual(check.long_dash_findings(root), [
            "t3/runtime.md:2: holds an en dash (U+2013) outside a numeric range",
            "t3/runtime.md:3: holds an en dash (U+2013) outside a numeric range",
            "t3/runtime.md:4: holds an en dash (U+2013) outside a numeric range",
        ])

    def test_checkout_scan_reports_a_long_dash_fails_when_the_build_hook_skips_the_finder(self):
        root = self._directory()
        self._write(root, "AGENTS.md", "a \u2014 b\n")
        self.assertIn("AGENTS.md:1: holds an em dash (U+2014)", check.checkout_scan(root))

    def test_the_checkout_has_no_long_dash_in_the_scanned_paths(self):
        self.assertEqual(check.long_dash_findings(ROOT), [])
