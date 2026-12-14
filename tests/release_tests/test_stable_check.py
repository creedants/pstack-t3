if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import unittest
import json
import shutil
from pathlib import Path

from tests import in_process

from .support import (
    setUpModule,
    ReleaseCase,
    ROOT,
    git,
    ENV,
    commit,
    state,
    repository,
)


MISSING = (
    "no stable check record; run setup-pstack and one small real item on the latest stable "
    "T3 Code release, record `Stable check: T3 Code 1.2.3 passed` in the release notes file, "
    "with 1.2.3 the version you ran, and pass it with --notes-file\n"
)


def invoke(repo, *args):
    return in_process.invoke(in_process.Invocation(
        program=repo / "scripts/release.py",
        argv=(*args, "--date", "2026-10-09"),
        env=ENV,
        cwd=repo.parent,
    ))


class StableCheckTest(ReleaseCase):
    def test_major_is_explicit_exact_and_still_requires_stable_proof(self):
        with repository() as repo:
            commit(repo, {"changes/a.md": "- a\n"}, day=2)
            before = state(repo)
            for version in ("1.1.0", "2.0.0", "0.2.1"):
                refused = invoke(repo, version, "--major", "--dry-run")
                self.assertEqual(refused.returncode, 1)
                self.assertIn("--major requires the next major version 1.0.0", refused.stderr)
            self.assertEqual(invoke(repo, "1.0.0", "--dry-run").returncode, 1)
            dry = invoke(repo, "1.0.0", "--major", "--dry-run")
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("## 1.0.0", dry.stdout)
            self.assertEqual(invoke(repo, "1.0.0", "--major").stderr, MISSING)
            self.assertEqual(state(repo), before)

    def test_one_point_zero_checks_evidence_before_touching_fragments(self):
        with repository() as repo:
            commit(repo, {"changes/a.md": "- a\n"}, day=2)
            notes = repo.parent / "notes.md"
            notes.write_text("Stable check: T3 Code 1.2.3 passed\n## New\na\n## Fixed\nb\n## Before you upgrade\nc\n")
            args = ("1.0.0", "--major", "--notes-file", str(notes))
            before = state(repo)
            self.assertIn("requires --evidence", invoke(repo, *args).stderr)
            self.assertEqual(state(repo), before)
            shutil.copy(ROOT / "scripts/benchmark_execution.py", repo / "scripts")
            source = Path("skills/pstack-run/scripts/observations.py")
            (repo / source).parent.mkdir(parents=True)
            shutil.copy(ROOT / source, repo / source)
            data = repo.parent / "trials.jsonl"
            args += ("--evidence", str(data))
            data.write_text("{}\n")
            before = state(repo)
            self.assertIn("evidence rejected", invoke(repo, *args).stderr)
            self.assertEqual(state(repo), before)
            head = git(repo, "rev-parse", "HEAD").strip()
            data.write_text("".join(json.dumps(dict(
                batch=batch, kind=kind, task=batch + kind, revision=head,
                model="codex/gpt-6.3-astra", proof=batch + kind + arm, arm=arm,
                seconds=seconds, tokens=100, interventions=0, defects=0)) + "\n"
                for batch in ("a", "b") for kind in ("fix", "review", "feature", "recovery")
                for arm, seconds in (("baseline", 10), ("candidate", 8))))
            result = invoke(repo, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((repo / "changes/a.md").exists())

    def test_real_release_without_notes_file_refuses(self):
        with repository() as repo:
            commit(repo, {"changes/a.md": "- a\n"}, day=2)
            before = state(repo)
            result = invoke(repo, "0.2.1")
            self.assertEqual((result.returncode, result.stdout, result.stderr), (1, "", MISSING))
            self.assertEqual(state(repo), before)

    def test_real_release_with_notes_file_holding_no_record_refuses(self):
        with repository() as repo:
            commit(repo, {"changes/a.md": "- a\n"}, day=2)
            notes = repo.parent / "notes.md"
            notes.write_text("# Release 0.2.1\n\n- fix one\n")
            before = state(repo)
            result = invoke(repo, "0.2.1", "--notes-file", str(notes))
            self.assertEqual((result.returncode, result.stdout, result.stderr), (1, "", MISSING))
            self.assertEqual(state(repo), before)

    def test_real_release_with_failed_record_refuses_and_names_version(self):
        with repository() as repo:
            commit(repo, {"changes/a.md": "- a\n"}, day=2)
            notes = repo.parent / "notes.md"
            notes.write_text("Stable check: T3 Code 1.2.3 failed\n")
            before = state(repo)
            result = invoke(repo, "0.2.1", "--notes-file", str(notes))
            self.assertEqual(
                (result.returncode, result.stdout, result.stderr),
                (1, "", "stable check on T3 Code 1.2.3 failed; record a passing result\n"),
            )
            self.assertEqual(state(repo), before)

    def test_dry_run_without_notes_file_prints_section(self):
        with repository() as repo:
            commit(repo, {"changes/a.md": "- a\n"}, day=2)
            before = state(repo)
            result = invoke(repo, "0.2.1", "--dry-run")
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertTrue(result.stdout.startswith("## 0.2.1 (2026-10-09)\n"))
            self.assertEqual(state(repo), before)


if __name__ == "__main__":
    unittest.main()
