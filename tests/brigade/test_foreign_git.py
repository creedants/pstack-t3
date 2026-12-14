if __package__ in (None, ""):
    import sys
    from pathlib import Path

    _repo_root = Path(__file__).resolve().parent
    while _repo_root != _repo_root.parent and not (_repo_root / "tests" / "isolation.py").is_file():
        _repo_root = _repo_root.parent
    sys.path.insert(0, str(_repo_root))
from tests import isolation

isolation.install()

import json
import os
import subprocess
import time
from pathlib import Path

from .support import BrigadeTest, ProcessReason, SCRIPT, real_process, setUpModule
from ._support.foreign_git import install
from ._support.names import _owner_words


class ForeignGitTest(BrigadeTest):
    """Brigade classifies a missing repository and remote without reading the caller's locale."""

    def foreign(self):
        return install(Path(self.temporary.name) / f"foreign-git-{time.time_ns()}")

    def environment(self, wrapper, **extra):
        """The live environment with the wrapper first on PATH and a French locale that reaches it.

        A separate process is needed for the environment, because the wrapper reads the locale and the
        log and sentinel variables from the process environment.
        """
        env = dict(os.environ)
        env["LANG"] = "fr_FR.UTF-8"
        env["LANGUAGE"] = "fr"
        for name in list(env):
            if name in ("LC_ALL", "LC_MESSAGES") or name.startswith("LC_ALL"):
                del env[name]
        env.update(wrapper.environment(env))
        env.update(extra)
        return env

    def brigade_run(self, env, *args, owner=False):
        argv = ["--store", str(self.store), "--at", str(self.at)]
        if owner:
            argv.extend(_owner_words(self.at))
        return real_process(ProcessReason.INHERITED_ENV, SCRIPT, [*argv, *args], env=env)

    def settings(self):
        return Path(self.project) / ".claude" / "settings.local.json"

    def detect(self, env):
        return self.brigade_run(env, "onboard", "--project-root", str(self.project), "--name", "Perf", "--detect")

    def test_the_wrapper_answers_in_french_and_c_locale_answers_in_english(self):
        wrapper = self.foreign()
        nowhere = Path(self.temporary.name) / "nowhere"
        nowhere.mkdir()
        command = [str(wrapper.directory / "git"), "-C", str(nowhere), "rev-parse", "--git-dir"]
        french = subprocess.run(command, capture_output=True, text=True, env=self.environment(wrapper))
        self.assertNotEqual(french.returncode, 0)
        self.assertIn("dépôt git", french.stderr)
        self.assertNotIn("not a git repository", french.stderr)
        english = subprocess.run(command, capture_output=True, text=True,
                                 env=self.environment(wrapper, LC_ALL="C"))
        self.assertNotEqual(english.returncode, 0)
        self.assertIn("not a git repository", english.stderr)
        self.assertNotIn("dépôt git", english.stderr)

    def test_open_outside_a_repository_writes_the_cap_under_a_foreign_git(self):
        result = self.brigade_run(self.environment(self.foreign()), "open", "--project-root", str(self.project),
                          "--name", "Perf", "--context-cap", "300000")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(self.settings().read_text())["autoCompactWindow"], 300000)

    def test_set_outside_a_repository_writes_the_cap_under_a_foreign_git(self):
        env = self.environment(self.foreign())
        opened = self.brigade_run(env, "open", "--project-root", str(self.project), "--name", "Perf")
        self.assertEqual(opened.returncode, 0, opened.stdout + opened.stderr)
        result = self.brigade_run(env, "set", "--context-cap", "90000", owner=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(self.settings().read_text())["autoCompactWindow"], 90000)

    def test_detect_outside_a_repository_reports_no_repository_under_a_foreign_git(self):
        result = self.detect(self.environment(self.foreign()))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        facts = json.loads(result.stdout)["facts"]
        self.assertEqual(facts["trunk"]["state"], "none")
        self.assertEqual(facts["trunk"]["value"], "no repository")
        self.assertEqual(facts["remote"]["state"], "none")
        self.assertEqual(facts["remote"]["value"], "no repository")
        self.assertEqual(facts["pr_ability"]["state"], "none")
        self.assertEqual(facts["pr_ability"]["value"], "no repository")

    def test_detect_without_origin_reports_no_remote_under_a_foreign_git(self):
        self.git_project()
        result = self.detect(self.environment(self.foreign()))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        facts = json.loads(result.stdout)["facts"]
        self.assertEqual(facts["remote"]["state"], "none")
        self.assertEqual(facts["remote"]["value"], "no remote")
        self.assertEqual(facts["pr_ability"]["state"], "no")

    def test_an_unrelated_git_failure_still_refuses_under_a_foreign_git(self):
        env = self.environment(self.foreign(), BRIGADE_FOREIGN_GIT_FAIL="rev-parse")
        opened = self.brigade_run(env, "open", "--project-root", str(self.project), "--name", "Perf",
                          "--context-cap", "300000")
        self.assertEqual(opened.returncode, 1, opened.stdout + opened.stderr)
        self.assertIn("git cannot say whether", opened.stderr)
        result = self.detect(env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        trunk = json.loads(result.stdout)["facts"]["trunk"]
        self.assertEqual(trunk["state"], "unknown")
        self.assertIn("unrelated wrapper failure", trunk["value"])
        self.assertNotEqual(trunk["value"], "no repository")

    def test_a_tracked_settings_file_still_refuses_under_a_foreign_git(self):
        self.git_project()
        self.settings().parent.mkdir(parents=True, exist_ok=True)
        self.settings().write_text("{}\n")
        for command in (["git", "-C", str(self.project), "add", "-A"],
                        ["git", "-C", str(self.project), "-c", "user.name=t", "-c", "user.email=t@t",
                         "commit", "-qm", "settings"]):
            subprocess.run(command, check=True, capture_output=True)
        result = self.brigade_run(self.environment(self.foreign()), "open", "--project-root", str(self.project),
                          "--name", "Perf", "--context-cap", "300000")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("is tracked by git", result.stderr)

    def test_the_repository_probe_receives_c_locale_and_the_callers_sentinel_and_language(self):
        wrapper = self.foreign()
        result = self.brigade_run(self.environment(wrapper), "open", "--project-root", str(self.project),
                          "--name", "Perf", "--context-cap", "300000")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = [json.loads(line) for line in wrapper.log.read_text().splitlines()]
        records = [call for call in calls if "rev-parse" in call["argv"]]
        self.assertTrue(records)
        for record in records:
            self.assertEqual(record["lc_all"], "C")
            self.assertEqual(record["sentinel"], wrapper.sentinel)
            self.assertEqual(record["long_message"], "fr_FR.UTF-8")
