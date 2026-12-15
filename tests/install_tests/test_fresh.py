"""Fresh install behavior."""

if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import errno
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests import in_process

from .support import setUpModule
from .support import NAMES
from .support import ROOT
from .support import _env
from .support import _run
from .support import run_install, make_checkout

PRIMARY = {"sharpen", "how", "pstack-run", "blast-radius", "recall"}


class FreshInstallTest(unittest.TestCase):
    def test_tstack_has_independent_links_and_ownership(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            skills = home / ".agents/skills"
            def check(*args):
                result = run_install(home, *args)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                return result.stdout

            check("--full")
            self.assertFalse((skills / "full-send").exists())
            check("uninstall")
            check("--verify")
            check("--tstack", "--dry-run")
            self.assertFalse((skills / "full-send").exists())
            for _ in range(2):
                self.assertEqual(check("--tstack", "--verify").count("10/10 tstack"), 4)
            self.assertEqual(check("doctor").count("5/5 pstack-t3"), 4)
            self.assertTrue(os.access(skills / "babysit-pr/scripts/pr-wait", os.X_OK))
            check("uninstall", "--tstack")
            self.assertFalse((skills / "full-send").is_symlink())
            check("doctor")
            check("--tstack")
            check("uninstall")
            self.assertEqual(check("doctor", "--tstack").count("10/10 tstack"), 4)

    def test_tstack_shipping_uses_local_review_and_recovers_upstream_install(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            skills = home / ".agents/skills"
            def check(*args):
                result = run_install(home, "--harness", "codex", *args)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                return result.stdout

            check("--tstack-upstream", "--verify")
            send = skills / "full-send/SKILL.md"
            self.assertEqual(send.resolve(), ROOT / "vendor/tstack/skills/full-send/SKILL.md")
            self.assertNotEqual(run_install(home, "--tstack").returncode, 0)
            check("uninstall", "--tstack-upstream")
            check("--tstack", "--verify")
            stop = (skills / "full-stop/SKILL.md").resolve()
            self.assertIn("**Never merge**", stop.read_text())
            self.assertIn("If you cannot prevent automatic merging, stop and", stop.read_text())
            review = send.resolve().with_name("review.md")
            for path, link, gate in ((send.resolve(), "review.md", "**Merge:**"),
                                     (stop, "../full-send/review.md", "**Stop at the gate:**")):
                text = path.read_text()
                self.assertTrue((path.parent / link).samefile(review))
                self.assertLess(text.index(f"[independent review]({link})"), text.index("**Open the PR:**"))
                self.assertLess(text.index("Require independent approval of the final diff"), text.index(gate))
            self.assertIn("orchestrator_capabilities", review.read_text())
            for name, source in (("sol-loop", "packs"), ("council", "vendor")):
                self.assertEqual((review.parent / ".." / name / "SKILL.md").resolve(),
                                 ROOT / source / "tstack/skills" / name / "SKILL.md")
            self.assertIn("Do not edit scoped files while review runs.",
                          (skills / "sol-loop/SKILL.md").read_text())
            self.assertFalse((home / ".claude/skills/full-send").exists())
            check("uninstall", "--tstack")
            self.assertFalse(send.parent.is_symlink())

    def test_tstack_refuses_conflicts_and_mixed_catalogs(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.assertNotEqual(run_install(home, "--full", "--tstack").returncode, 0)
            foreign = home / ".claude/skills/council"
            foreign.mkdir(parents=True)
            (foreign / "SKILL.md").write_text("keep")
            self.assertNotEqual(run_install(home, "--tstack").returncode, 0)
            self.assertFalse((home / ".agents/skills/file-pr").is_symlink())
            self.assertEqual((foreign / "SKILL.md").read_text(), "keep")

    def test_core_is_five_entries_per_provider_and_leaves_optional_conflicts_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            foreign = home / ".grok/skills/swarm"
            foreign.mkdir(parents=True)
            (foreign / "SKILL.md").write_text("keep")
            result = run_install(home, "--verify")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count("5/5 pstack-t3"), 4)
            for folder in (".agents", ".claude", ".cursor", ".grok"):
                skills = home / folder / "skills"
                self.assertEqual({p.name for p in skills.iterdir() if p.is_symlink()}, PRIMARY)
                entry = (skills / "pstack-run/SKILL.md").resolve()
                self.assertTrue((entry.parent / "../pstack-runtime/isolation.md").is_file())
                self.assertTrue((entry.parent / "scripts/route.py").is_file())
            self.assertNotEqual(run_install(home, "--full").returncode, 0)
            self.assertFalse((home / ".agents/skills/swarm").exists())
            self.assertEqual(run_install(home, "uninstall").returncode, 0)
            self.assertEqual((foreign / "SKILL.md").read_text(), "keep")

    def test_requested_skills_are_scoped_persistent_and_repaired_without_full_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            links = home / ".agents/skills"
            args = ("--harness", "codex", "--skill", "swarm", "--skill", "why")
            self.assertNotEqual(run_install(home, "--skill", "../swarm").returncode, 0)
            self.assertFalse(links.exists())
            self.assertEqual(run_install(home, *args, "--verify").returncode, 0)
            self.assertEqual({p.name for p in links.iterdir()}, PRIMARY | {"swarm", "why"})
            (links / "swarm").unlink()
            self.assertEqual(run_install(home, "doctor", "--harness", "codex").returncode, 1)
            result = run_install(home, "--verify")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count("5/5 pstack-t3"), 3)
            self.assertIn("7/7 pstack-t3", result.stdout)
            self.assertTrue((links / "swarm").is_symlink())
            self.assertEqual(run_install(home, "uninstall").returncode, 0)
            self.assertFalse((links / "why").is_symlink())

    def test_full_upgrade_is_scoped_and_missing_links_are_repaired(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            scope = ("--project", str(home / "project"))
            self.assertEqual(run_install(home, *scope).returncode, 0)
            codex = (*scope, "--harness", "codex", "--full")
            self.assertEqual(run_install(home, "doctor", *codex).returncode, 1)
            self.assertEqual(run_install(home, *codex, "--verify").returncode, 0)
            links = home / "project/.agents/skills"
            (links / "swarm").unlink()
            self.assertEqual(run_install(home, "doctor", *scope).returncode, 1)
            repair = run_install(home, *scope, "--verify")
            self.assertEqual(repair.returncode, 0, repair.stdout + repair.stderr)
            self.assertTrue((links / "swarm").is_symlink())
            self.assertEqual(repair.stdout.count("5/5 pstack-t3"), 3)
            self.assertEqual(run_install(home, *scope, "uninstall").returncode, 0)
            self.assertEqual(run_install(home, *scope).returncode, 0)
            self.assertEqual({p.name for p in links.iterdir()}, PRIMARY)

    def test_missing_generated_core_cannot_expand_into_a_full_install(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            checkout = make_checkout(home, "incomplete")
            source = checkout / "t3/added/pstack-run/SKILL.md"
            source.parent.mkdir(parents=True)
            source.touch()
            for command in ("install", "doctor"):
                result = _run(home, checkout, (command,))
                self.assertEqual(result.returncode, 1)
                self.assertIn("skills/pstack-run is missing", result.stdout + result.stderr)
            self.assertFalse((home / ".agents").exists())

    def test_install_and_verify_obeys_harness_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for _ in range(2):
                result = run_install(home, "--verify", "--harness", "codex")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("codex  ", result.stdout)
                self.assertIn("pstack-t3", result.stdout)
                self.assertNotIn("claude  ", result.stdout)
                self.assertTrue((home / ".agents/skills/pstack-run/SKILL.md").is_file())

    def test_doctor_flags_only_retired_links_to_this_checkout_without_deleting_them(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.assertEqual(run_install(home, "--harness", "codex").returncode, 0)
            links = home / ".agents/skills"
            (links / "other").symlink_to(home / "gone")
            retired = links / "retired"
            retired.symlink_to(ROOT / "skills/retired")
            for command in ("doctor", "--verify"):
                result = run_install(home, command, "--harness", "codex")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f"{retired} points to this checkout without a SKILL.md", result.stdout)
                self.assertNotIn(str(links / "other"), result.stdout)
                self.assertTrue(retired.is_symlink())
            retired.unlink()
            self.assertEqual(run_install(home, "doctor", "--harness", "codex").returncode, 0)

    def test_verify_rejects_mutually_exclusive_operations_before_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for arg in ("--dry-run", "doctor", "uninstall"):
                self.assertEqual(run_install(home, arg, "--verify").returncode, 2)
            self.assertEqual(list(home.iterdir()), [])

    def test_doctor_counts_each_primary_skill_once(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest import mock
        from scripts._install import doctor

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "ours").mkdir()
            (base / "foreign").mkdir()
            (base / "broken").symlink_to("absent")
            output = StringIO()
            with mock.patch.object(doctor, "points_here", side_effect=lambda path: path.name == "ours") as owns:
                with redirect_stdout(output):
                    healthy = doctor.link_health("grok", base, ["ours", "foreign", "broken"], None, True)
            self.assertFalse(healthy)
            self.assertIn("1/3 pstack-t3, 1 taken by other copies (foreign), 1 missing", output.getvalue())
            self.assertEqual(owns.call_args_list, [mock.call(base / "ours"), mock.call(base / "foreign")])


    def test_fresh_install_links_every_skill_and_rerun_adds_no_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            names = sorted(p.name for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())
            first = run_install(home, "--full")
            self.assertEqual(first.returncode, 0, first.stderr)
            for harness in (".claude", ".agents", ".grok", ".cursor"):
                for name in names:
                    link = home / harness / "skills" / name
                    self.assertTrue(link.is_symlink(), link)
                    self.assertEqual(link.resolve(), (ROOT / "skills" / name).resolve(), link)
                    self.assertEqual((link / "SKILL.md").read_bytes(), (ROOT / "skills" / name / "SKILL.md").read_bytes())
            backups = home / ".config/pstack-t3/backups"
            self.assertFalse(backups.exists(), "a fresh install created a backup directory")
            again = run_install(home)
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn("already installed", again.stdout)
            self.assertFalse(backups.exists(), "rerunning install created a backup directory")

    def test_replace_saves_the_old_skill_and_rerun_adds_no_empty_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            swarm = home / ".grok/skills/swarm"
            swarm.mkdir(parents=True)
            (swarm / "SKILL.md").write_text("foreign-skill\n")
            refused = run_install(home, "--full", "--harness", "grok")
            self.assertNotEqual(refused.returncode, 0)
            self.assertFalse((home / ".grok/skills/poteto-mode").exists())
            replaced = run_install(home, "--full", "--harness", "grok", "--replace")
            self.assertEqual(replaced.returncode, 0, replaced.stderr)
            saved = list((home / ".config/pstack-t3/backups").rglob("SKILL.md"))
            self.assertEqual([path.read_text() for path in saved], ["foreign-skill\n"])
            stamps = sorted(p.name for p in (home / ".config/pstack-t3/backups").iterdir() if p.is_dir())
            self.assertEqual(len(stamps), 1)
            again = run_install(home, "--harness", "grok")
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn("already installed", again.stdout)
            stamps_after = sorted(p.name for p in (home / ".config/pstack-t3/backups").iterdir() if p.is_dir())
            self.assertEqual(stamps_after, stamps)
            removed = run_install(home, "--harness", "grok", "uninstall")
            self.assertEqual(removed.returncode, 0, removed.stderr)
            self.assertEqual((swarm / "SKILL.md").read_text(), "foreign-skill\n")
            self.assertFalse((home / ".grok/skills/poteto-mode").exists())
