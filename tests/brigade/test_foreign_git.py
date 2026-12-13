if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

from .support import BrigadeTest, json, setUpModule, subprocess
from ._support.foreign_git import NOT_A_REPOSITORY, use_french_git


class FrenchGitTest(BrigadeTest):
    """Brigade decides the same when git answers in French, as it does in a French shell on a Mac."""

    def setUp(self):
        super().setUp()
        use_french_git(self)

    def detect(self):
        return json.loads(self.brigade("onboard", "--project-root", str(self.project), "--name", "Perf", "--detect"))

    def test_the_stub_answers_in_french_outside_a_repository(self):
        found = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=self.project, capture_output=True, text=True)
        self.assertEqual((found.returncode, found.stderr.strip()), (128, NOT_A_REPOSITORY))

    def test_open_writes_the_cap_into_a_project_in_no_repository(self):
        opened = self.brigade("open", "--project-root", str(self.project), "--name", "Perf", "--context-cap", "300000")
        self.assertEqual(opened, f"opened {self.at}")
        settings = self.project / ".claude" / "settings.local.json"
        self.assertEqual(settings.read_text(), '{\n  "autoCompactWindow": 300000\n}\n')

    def test_onboard_reads_a_project_in_no_repository_as_none(self):
        facts = self.detect()["facts"]
        for name in ("trunk", "remote", "pr_ability"):
            with self.subTest(fact=name):
                self.assertEqual((facts[name]["state"], facts[name]["value"]), ("none", "no repository"))

    def test_onboard_reads_a_repository_with_no_origin_as_no_remote(self):
        self.git_project()
        remote = self.detect()["facts"]["remote"]
        self.assertEqual((remote["state"], remote["value"]), ("none", "no remote"))
