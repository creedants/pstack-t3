"""Check command examples in the three brigade and landing skill files and their generated copies.

Use the real argparse parsers for command names and long options. Compare CLI
reference links with headings in the generated pages. Detached --flag tokens in
prose or standalone code spans bind only to the immediately preceding recognized
invocation in the same sentence, unless -- or an unknown subcommand already
ended checking.
"""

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
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from _check.fragments import _heading_slugs  # noqa: E402
from tests._skill_cli_scanner import (  # noqa: E402
    find_cli_errors,
    find_cli_errors_with_counts,
    find_fragment_errors,
    tool_specs,
)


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


CORE_REL = ("brigade/SKILL.md", "brigade/script.md", "landing/SKILL.md")
SKILL_FILES = tuple(f"t3/added/{rel}" for rel in CORE_REL)
GENERATED_FILES = tuple(f"skills/{rel}" for rel in CORE_REL)


class SkillCliNamesTest(unittest.TestCase):
    def test_skill_files_name_only_existing_subcommands_and_flags(self):
        specs = tool_specs()
        total, counts = [], {"brigade": 0, "land": 0}
        for name in SKILL_FILES + GENERATED_FILES:
            file_errors, file_counts = find_cli_errors_with_counts((ROOT / name).read_text(), specs, name)
            total.extend(file_errors)
            for tool in counts:
                counts[tool] += file_counts[tool]
        self.assertEqual(total, [])
        self.assertGreater(counts["brigade"], 0)
        self.assertGreater(counts["land"], 0)

    def test_planted_bad_flag_and_subcommand_fail(self):
        specs = tool_specs()
        cases = [
            ("`$B status --bogus`", "--bogus"),
            ("`$B status` is fine, but `--bogus` is not", "--bogus"),
            ("`$L status --repo x`", "--repo"),
            ("`land.py status --bogus`", "--bogus"),
            ("`$B status` prints one line. `$B fire --from-report x`", "--from-report"),
            ("`$B dish D1 --state dropped`. Rerun `$B brief` with `--state`.", "--state"),
            ("run $B bogus", "bogus"),
            ("run $B ticket bogus", "bogus"),
            ("run $L bogus", "bogus"),
            ("run $L lease bogus", "bogus"),
            ("run brigade.py bogus", "bogus"),
            ("run land.py bogus", "bogus"),
            ("```bash\n$B status | $B bogus\n```", "bogus"),
            ("```bash\n$L init --mode human|merge|push|local --bogus\n```", "--bogus"),
            ("```bash\n$B ticket add --kind fix|feature --bogus\n```", "--bogus"),
            ("```bash\n$L init --mode=human|merge|push|local --bogus\n```", "--bogus"),
            ("```bash\n$B open [--mode light|full] --bogus\n```", "--bogus"),
            ("```bash\n$B status \\\n  --bogus\n```", "--bogus"),
            ('```bash\nB="python3 <skills>/brigade/scripts/brigade.py --bogus"\n```', "--bogus"),
            ("Run `$B status` with --bogus.", "--bogus"),
            ("Run `$L status` with `--repo`, then run `$L slot -- python3 scripts/check.py`.", "--repo"),
            ("Run $B `bogus`.", "bogus"),
            ("Run `$B` `bogus`.", "bogus"),
            ("Run $B ticket `bogus`.", "bogus"),
            ("run $B `ticket` bogus", "bogus"),
            ("run $B `--at /tmp` bogus", "bogus"),
            ("`$B` takes `--bogus`.", "--bogus"),
            ("`brigade.py` with `--bogus`.", "--bogus"),
            ("`echo hi; $B bogus`", "bogus"),
            ("Run $B `ticket` `add --bogus`", "--bogus"),
            ("Run $B `ticket` `bogus`", "bogus"),
            ("Run `$B` `ticket` `add --bogus`", "--bogus"),
            ("Run `$B` `ticket` `bogus`", "bogus"),
            ("Run $B status; it takes --bogus.", "--bogus"),
        ]
        for body, token in cases:
            with self.subTest(body=body):
                errors = find_cli_errors(body + "\n", specs, "planted.md")
                self.assertTrue(any("planted.md:" in e and token in e for e in errors), (body, errors))
        refill = next(
            line
            for line in (ROOT / "t3/added/brigade/reference/service.md").read_text().splitlines()
            if line.startswith("**Refill.**")
        )
        for body in (
            "`$L --repo x status`",
            "run $B --at /tmp status",
            "run $L slot -- pytest --unknown",
            '```bash\nB="python3 <skills>/brigade/scripts/brigade.py --help"\n```',
            '`$B ticket add --summary "Fix land.py status" --kind fix`',
            "`$L status; $L resume`",
            "```bash\n$B status|grep x\n```",
            "Run `$L slot --` and then pytest with --unknown.",
            "Run `$L slot -- pytest` with `--unknown`.",
            "Run $L slot `--` pytest --quiet",
            "Run $L slot `--` `pytest --quiet`",
            "Run `$L slot` `--` pytest --quiet",
            "Run `$B status`. `--bogus` is elsewhere.",
            refill,
        ):
            with self.subTest(ok=body):
                self.assertEqual(find_cli_errors(body + "\n", specs, "ok.md"), [])

    def test_current_skill_sentences_are_checked(self):
        specs, sk, sc = tool_specs(), "t3/added/brigade/SKILL.md", "t3/added/brigade/script.md"
        for name, old in (
            (sk, "`--mode full "),
            (sk, 'full --reason "'),
            (sc, "`$B dish <id> --reported` or a move out"),
            (sc, "only `--role`"),
            (sc, "`--catalog`"),
            (sc, "`--parent` besides"),
        ):
            with self.subTest(old):
                text = (ROOT / name).read_text().replace(old, re.sub(r"--[a-z-]+", "--bogus", old, count=1), 1)
                self.assertIn("unknown brigade flag --bogus", "".join(find_cli_errors(text, specs, name)))

    def test_double_dash_stops_slot_flag_checking(self):
        specs = tool_specs()
        self.assertEqual(find_cli_errors("```bash\n$L slot --exclusive -- pytest --unknown\n```\n", specs, "slot.md"), [])
        errors = find_cli_errors("```bash\n$L slot --bogus -- pytest\n```\n", specs, "slot.md")
        self.assertEqual(errors, ["slot.md:2: unknown land flag --bogus"])

    def test_other_tools_on_same_line_do_not_false_flag(self):
        specs = tool_specs()
        self.assertEqual(find_cli_errors("Run `$B status` and `roles.py show --brief-mode light`.\n", specs, "tools.md"), [])
        errors = find_cli_errors("Run `$B status` and `roles.py show --brief-mode light`, with `--bogus`.\n", specs, "tools.md")
        self.assertEqual(errors, ["tools.md:1: unknown brigade flag --bogus"])

    def test_docs_cli_fragment_links_match_generated_headings(self):
        pages = {name: _heading_slugs((ROOT / f"docs/cli/{name}.md").read_text()) for name in ("brigade", "land")}
        total = [e for name in SKILL_FILES + GENERATED_FILES for e in find_fragment_errors((ROOT / name).read_text(), pages, name)]
        self.assertEqual(total, [])
        planted = (ROOT / SKILL_FILES[2]).read_text() + "\nSee [x](https://github.com/creedants/pstack-t3/blob/main/docs/cli/land.md#landpy-nope).\n"
        errors = find_fragment_errors(planted, pages, SKILL_FILES[2])
        self.assertEqual(len(errors), 1)
        self.assertIn("landpy-nope", errors[0])


if __name__ == "__main__":
    unittest.main()
