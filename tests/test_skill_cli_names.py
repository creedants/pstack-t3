"""Verify brigade.py and land.py subcommands and long flags in the three core skill files.

Checks t3/added/brigade/SKILL.md, t3/added/brigade/script.md, t3/added/landing/SKILL.md,
and their generated copies under skills/. Loads the real parsers in process via
scripts/cli_reference.py and checks invocations starting with $B, $L, brigade.py, or
land.py (outside link text), their --* long flags, and bare `--flag` spans sharing a
sentence with or following such an invocation on the same line (not short flags, choices,
argument values, or unprefixed spans like `dish --state`), plus GitHub fragment links to
docs/cli/brigade.md and docs/cli/land.md.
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

import argparse
import os
import re
import shlex
import sys
import unittest
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cli_reference  # noqa: E402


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


@dataclass
class CommandSpec:
    """The flags and subcommands valid at one parser level."""

    flags: frozenset = frozenset()
    flag_takes_value: dict = field(default_factory=dict)
    subcommands: dict = field(default_factory=dict)


def build_spec(parser):
    """Build a CommandSpec from an argparse parser for the flags valid at each parser level."""
    flags = {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            continue
        for option in action.option_strings:
            if option.startswith("--"):
                flags[option] = action.nargs != 0
    subcommands = {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                subcommands[name] = build_spec(child)
    return CommandSpec(flags=frozenset(flags), flag_takes_value=dict(flags), subcommands=subcommands)


_SPECS = None


def tool_specs():
    """Load the real brigade.py and land.py parsers in process, once."""
    global _SPECS
    if _SPECS is None:
        _SPECS = {
            "brigade": build_spec(cli_reference.load(ROOT / "t3/added/brigade/scripts/brigade.py")),
            "land": build_spec(cli_reference.load(ROOT / "t3/added/landing/scripts/land.py")),
        }
    return _SPECS


_TOOL_RE = re.compile(r"(brigade\.py|land\.py)\b")
_ALIAS_RE = re.compile(r"^\$([BL])\b", re.DOTALL)
_SPAN_RE = re.compile(r"(`+)(.+?)\1")
_SENTENCE_RE = re.compile(r"(?<=[.?!])\s+")
_BARE_COMMAND_RE = re.compile(r"\$[BL]\b|brigade\.py\b|land\.py\b")
_LINK_RE = re.compile(r"https://github\.com/creedants/pstack-t3/blob/main/docs/cli/(brigade|land)\.md(#[^\s)]+)?")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.*?)\s*$", re.MULTILINE)


_ASSIGN_RE = re.compile(r'^[A-Z_][A-Z0-9_]*=(["\'])(.*)\1$')
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def _as_command(text):
    """Return (tool, rest) when text invokes brigade.py or land.py, else None."""
    stripped = text.strip()
    assigned = _ASSIGN_RE.match(stripped)
    if assigned is not None:
        stripped = assigned.group(2).strip()
    match = _TOOL_RE.search(stripped)
    if match is not None:
        tool = "brigade" if match.group(1) == "brigade.py" else "land"
        return tool, stripped[match.end():]
    match = _ALIAS_RE.match(stripped)
    if match is not None:
        return ("brigade" if match.group(1) == "B" else "land"), stripped[match.end():]
    return None


def _strip_comment(line):
    """Cut a fenced-block # comment, keeping # inside quotes."""
    out = []
    quote = None
    for char in line:
        if quote is not None:
            out.append(char)
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
            out.append(char)
        elif char == "#":
            break
        else:
            out.append(char)
    return "".join(out)


def _split_segments(line):
    """Split a fenced-block line on ;, &&, ||, and | outside quotes."""
    parts = []
    buf = []
    quote = None
    i = 0
    while i < len(line):
        char = line[i]
        if quote is not None:
            buf.append(char)
            if char == quote:
                quote = None
            i += 1
        elif char in ("'", '"'):
            quote = char
            buf.append(char)
            i += 1
        elif line.startswith("&&", i) or line.startswith("||", i):
            parts.append("".join(buf))
            buf = []
            i += 2
        elif char in (";", "|"):
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(char)
            i += 1
    parts.append("".join(buf))
    return parts


def _is_placeholder(token):
    return token.startswith("<") or token == "..."


def _tokenize(segment):
    try:
        tokens = shlex.split(segment, posix=True)
    except ValueError:
        tokens = segment.split()
    glued = []
    buf = None
    for token in tokens:
        if buf is None:
            if token.startswith("<") and ">" not in token:
                buf = token
            else:
                glued.append(token)
        else:
            buf += " " + token
            if ">" in token:
                glued.append(buf)
                buf = None
    if buf is not None:
        glued.append(buf)
    return glued


def _clean_token(token, strip_trailing_punct=False):
    if token.startswith("["):
        token = token[1:]
    if token.endswith("]") and not token.startswith("<"):
        token = token[:-1]
    if strip_trailing_punct:
        token = token.rstrip(".,;:)")
    return token


def _walk_argv(tool, tokens, spec, source, line, strip_trailing_punct=False):
    """Check subcommands and flags, returning (errors, resolved spec)."""
    errors = []
    i = 0
    count = len(tokens)
    while i < count:
        token = _clean_token(tokens[i], strip_trailing_punct=strip_trailing_punct)
        if token == "--":
            break
        if token.startswith("--"):
            name = token.split("=", 1)[0]
            if name in spec.flags:
                if "=" not in token and spec.flag_takes_value.get(name, False):
                    if i + 1 < count and not _clean_token(tokens[i + 1], strip_trailing_punct=strip_trailing_punct).startswith("--"):
                        i += 1
            else:
                errors.append(f"{source}:{line}: unknown {tool} flag {name}")
        elif token == "-" or (token.startswith("-") and not token.startswith("--")):
            pass
        elif _is_placeholder(token) or token == "":
            pass
        elif spec.subcommands:
            if token in spec.subcommands:
                spec = spec.subcommands[token]
            else:
                errors.append(f"{source}:{line}: unknown {tool} subcommand {token}")
                break
        else:
            pass
        i += 1
    return errors, spec


def _check_bare_flags(tokens, candidates, source, line):
    """Check a bare --flag span against the candidate resolved specs."""
    errors = []
    specs = [spec for _, _, spec in candidates]
    i = 0
    count = len(tokens)
    while i < count:
        token = _clean_token(tokens[i])
        if token == "--":
            break
        if token.startswith("--"):
            name = token.split("=", 1)[0]
            if not any(name in spec.flags for spec in specs):
                errors.append(f"{source}:{line}: unknown flag {name}")
            elif "=" not in token and any(spec.flag_takes_value.get(name, False) for spec in specs):
                if i + 1 < count and not _clean_token(tokens[i + 1]).startswith("--"):
                    i += 1
        i += 1
    return errors


def find_cli_errors_with_counts(text, specs, source):
    """Check $B, $L, brigade.py, and land.py subcommands and long flags in text, returning (errors, counts)."""
    errors = []
    counts = {"brigade": 0, "land": 0}
    fence = None
    pending_line = None
    pending_buf = ""

    def flush_fenced():
        nonlocal pending_line, pending_buf
        if not pending_buf:
            return
        for segment in _split_segments(pending_buf):
            found = _as_command(segment)
            if found is None:
                continue
            tool, rest = found
            segment_errors, _ = _walk_argv(tool, _tokenize(rest), specs[tool], source, pending_line)
            errors.extend(segment_errors)
            counts[tool] += 1
        pending_line = None
        pending_buf = ""

    for lineno, line in enumerate(text.splitlines(), 1):
        fence_match = _FENCE_RE.match(line)
        if fence is None:
            if fence_match is not None and not (fence_match.group(1)[0] == "`" and "`" in fence_match.group(2)):
                fence = (fence_match.group(1)[0], len(fence_match.group(1)))
                continue
        else:
            if (
                fence_match is not None
                and fence_match.group(1)[0] == fence[0]
                and len(fence_match.group(1)) >= fence[1]
                and fence_match.group(2).strip() == ""
            ):
                flush_fenced()
                fence = None
                continue
            stripped = _strip_comment(line).rstrip()
            if pending_line is None:
                pending_line = lineno
            if stripped.endswith("\\"):
                pending_buf += stripped[:-1] + " "
                continue
            pending_buf += stripped
            flush_fenced()
            continue
        spans = list(_SPAN_RE.finditer(line))
        masked = line
        for span in reversed(spans):
            masked = masked[: span.start()] + " " * (span.end() - span.start()) + masked[span.end():]
        boundaries = [match.start() for match in _SENTENCE_RE.finditer(masked)]

        def sentence_of(pos):
            return sum(1 for start in boundaries if start < pos)

        commands = []
        for span in spans:
            found = _as_command(span.group(2))
            if found is None:
                continue
            tool, rest = found
            segment_errors, resolved = _walk_argv(tool, _tokenize(rest), specs[tool], source, lineno)
            errors.extend(segment_errors)
            counts[tool] += 1
            commands.append((span.start(), sentence_of(span.start()), tool, resolved))
        for match in _BARE_COMMAND_RE.finditer(masked):
            before = masked[: match.start()]
            if before.rstrip().endswith("["):
                continue
            word = match.group(0)
            if word.startswith("$"):
                tool = "brigade" if word == "$B" else "land"
            else:
                tool = "brigade" if word == "brigade.py" else "land"
            rest = masked[match.end():]
            end = len(masked)
            for stop in _SENTENCE_RE.finditer(masked, match.end()):
                end = stop.start()
                break
            segment_errors, resolved = _walk_argv(
                tool, _tokenize(rest[: end - match.end()]), specs[tool], source, lineno, strip_trailing_punct=True
            )
            errors.extend(segment_errors)
            counts[tool] += 1
            commands.append((match.start(), sentence_of(match.start()), tool, resolved))
        for span in spans:
            body = span.group(2).strip()
            if not body.startswith("--"):
                continue
            if _as_command(body) is not None:
                continue
            current = [(pos, tool, spec) for pos, sent, tool, spec in commands if sent == sentence_of(span.start())]
            if current:
                candidates = current
            else:
                candidates = [(pos, tool, spec) for pos, sent, tool, spec in commands if pos < span.start()]
            if not candidates:
                continue
            errors.extend(_check_bare_flags(_tokenize(body), candidates, source, lineno))
    flush_fenced()
    return errors, counts


def find_cli_errors(text, specs, source):
    """Check $B, $L, brigade.py, and land.py subcommands and long flags in text, returning error lines."""
    errors, _ = find_cli_errors_with_counts(text, specs, source)
    return errors


def heading_slugs(page_text):
    """Return the GitHub-style heading slugs of a docs/cli page."""
    slugs = set()
    for match in _HEADING_RE.finditer(page_text):
        slug = match.group(1).strip().lower()
        slug = re.sub(r"[^\w\s-]", "", slug)
        slug = re.sub(r"\s+", "-", slug)
        slugs.add(slug)
    return slugs


def find_fragment_errors(text, pages, source):
    """Check GitHub docs/cli/brigade.md and docs/cli/land.md fragment links against real headings."""
    errors = []
    for match in _LINK_RE.finditer(text):
        page = match.group(1)
        fragment = match.group(2)
        if fragment is None:
            continue
        lineno = text.count("\n", 0, match.start()) + 1
        slug = fragment[1:]
        if slug not in pages[page]:
            errors.append(f"{source}:{lineno}: unknown docs/cli/{page}.md fragment #{slug}")
    return errors


SKILL_FILES = (
    "t3/added/brigade/SKILL.md",
    "t3/added/brigade/script.md",
    "t3/added/landing/SKILL.md",
)
GENERATED_FILES = (
    "skills/brigade/SKILL.md",
    "skills/brigade/script.md",
    "skills/landing/SKILL.md",
)


class SkillCliNamesTest(unittest.TestCase):
    def test_skill_files_name_only_existing_subcommands_and_flags(self):
        specs = tool_specs()
        total = []
        counts = {"brigade": 0, "land": 0}
        for name in SKILL_FILES + GENERATED_FILES:
            text = (ROOT / name).read_text()
            file_errors, file_counts = find_cli_errors_with_counts(text, specs, name)
            total.extend(file_errors)
            for tool in counts:
                counts[tool] += file_counts[tool]
        self.assertEqual(total, [])
        self.assertGreater(counts["brigade"], 0)
        self.assertGreater(counts["land"], 0)

    def test_planted_bad_flag_and_subcommand_fail(self):
        specs = tool_specs()
        cases = [
            ("`$B status --bogus` fails", "--bogus"),
            ("`$B status` is fine, but `--bogus` is not", "--bogus"),
            ("`$L status --bogus` fails", "--bogus"),
            ("`land.py status --bogus` fails", "--bogus"),
            ("`$B status` prints one line. `$B fire --from-report x` misfiles", "--from-report"),
            ("`$B dish D1 --state dropped`. Rerun `$B brief` with `--state`.", "--state"),
            ("`$L status --repo x` puts a top-level flag after a subcommand", "--repo"),
            ("run $B bogus here", "bogus"),
            ("run $B ticket bogus here", "bogus"),
            ("run $L bogus here", "bogus"),
            ("run $L lease bogus here", "bogus"),
            ("run brigade.py bogus here", "bogus"),
            ("run land.py bogus here", "bogus"),
            ("```bash\n$B status | $B bogus\n```", "bogus"),
            ("```bash\n$B status \\\n  --bogus\n```", "--bogus"),
            ("```bash\nB=\"python3 <skills>/brigade/scripts/brigade.py --bogus\"\n```", "--bogus"),
        ]
        for body, token in cases:
            with self.subTest(body=body):
                errors = find_cli_errors(body + "\n", specs, "planted.md")
                self.assertTrue(errors, body)
                self.assertTrue(any("planted.md:" in error and token in error for error in errors), errors)
        self.assertEqual(find_cli_errors("`$L --repo x status`\n", specs, "ok.md"), [])
        assignment_ok = '```bash\nB="python3 <skills>/brigade/scripts/brigade.py --help"\n```\n'
        self.assertEqual(find_cli_errors(assignment_ok, specs, "assign.md"), [])
        for rel, needle, replacement in (
            ("t3/added/brigade/SKILL.md", "`$B inbox take`", "`$B inbox take --nonexistent-flag`"),
            ("t3/added/landing/SKILL.md", "`land.py status`", "`land.py status --nonexistent-flag`"),
        ):
            with self.subTest(mutated=rel):
                source_text = (ROOT / rel).read_text()
                self.assertIn(needle, source_text)
                mutated = source_text.replace(needle, replacement, 1)
                errors = find_cli_errors(mutated, specs, rel)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("--nonexistent-flag", errors[0])

    def test_double_dash_stops_slot_flag_checking(self):
        specs = tool_specs()
        passing = "```bash\n$L slot --exclusive -- pytest --unknown\n```\n"
        self.assertEqual(find_cli_errors(passing, specs, "slot.md"), [])
        failing = "```bash\n$L slot --bogus -- pytest\n```\n"
        errors = find_cli_errors(failing, specs, "slot.md")
        self.assertEqual(len(errors), 1)
        self.assertIn("slot.md:2", errors[0])
        self.assertIn("--bogus", errors[0])

    def test_other_tools_on_same_line_do_not_false_flag(self):
        specs = tool_specs()
        passing = "Run `$B status` and `roles.py show --brief-mode light`.\n"
        self.assertEqual(find_cli_errors(passing, specs, "tools.md"), [])
        failing = "Run `$B status` and `roles.py show --brief-mode light`, with `--bogus`.\n"
        errors = find_cli_errors(failing, specs, "tools.md")
        self.assertEqual(len(errors), 1)
        self.assertIn("tools.md:1", errors[0])
        self.assertIn("--bogus", errors[0])

    def test_docs_cli_fragment_links_match_generated_headings(self):
        pages = {
            "brigade": heading_slugs((ROOT / "docs/cli/brigade.md").read_text()),
            "land": heading_slugs((ROOT / "docs/cli/land.md").read_text()),
        }
        total = []
        for name in SKILL_FILES + GENERATED_FILES:
            text = (ROOT / name).read_text()
            total.extend(find_fragment_errors(text, pages, name))
        self.assertEqual(total, [])
        planted = (ROOT / SKILL_FILES[2]).read_text()
        planted += "\nSee [missing](https://github.com/creedants/pstack-t3/blob/main/docs/cli/land.md#landpy-nope).\n"
        errors = find_fragment_errors(planted, pages, SKILL_FILES[2])
        self.assertEqual(len(errors), 1)
        self.assertIn("landpy-nope", errors[0])


if __name__ == "__main__":
    unittest.main()
