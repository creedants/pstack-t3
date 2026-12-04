"""Check command examples in the three brigade and landing skill files and their generated copies.

Use the real argparse parsers for command names and long options. Compare CLI
reference links with headings in the generated pages.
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
from _check.fragments import _fence_open, _heading_slugs, _is_fence_close  # noqa: E402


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
    flags: dict = field(default_factory=dict)
    subcommands: dict = field(default_factory=dict)


def build_spec(parser):
    flags = {}
    subcommands = {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                subcommands[name] = build_spec(child)
            continue
        for option in action.option_strings:
            if option.startswith("--"):
                flags[option] = action.nargs != 0
    return CommandSpec(flags=flags, subcommands=subcommands)


_SPECS = None


def tool_specs():
    global _SPECS
    if _SPECS is None:
        _SPECS = {
            "brigade": build_spec(cli_reference.load(ROOT / "t3/added/brigade/scripts/brigade.py")),
            "land": build_spec(cli_reference.load(ROOT / "t3/added/landing/scripts/land.py")),
        }
    return _SPECS


_SCRIPT_RE = re.compile(r"^(?:python3? +)?(?:\S+/)?(brigade\.py|land\.py)\b")
_ALIAS_RE = re.compile(r"^\$([BL])\b", re.DOTALL)
_SPAN_RE = re.compile(r"(`+)(.+?)\1")
_SENTENCE_RE = re.compile(r"(?<=[.?!])\s+")
_BARE_COMMAND_RE = re.compile(r"\$[BL]\b|brigade\.py\b|land\.py\b")
_BARE_FLAG_RE = re.compile(r"--[A-Za-z0-9][A-Za-z0-9-]*")
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"https://github\.com/creedants/pstack-t3/blob/main/docs/cli/(brigade|land)\.md(#[^\s)]+)?")

_ASSIGN_RE = re.compile(r'^[A-Z_][A-Z0-9_]*=(["\'])(.*)\1$')


def _as_command(text):
    stripped = text.strip()
    assigned = _ASSIGN_RE.match(stripped)
    if assigned is not None:
        stripped = assigned.group(2).strip()
    match = _ALIAS_RE.match(stripped)
    if match is not None:
        return ("brigade" if match.group(1) == "B" else "land"), stripped[match.end():]
    match = _SCRIPT_RE.match(stripped)
    if match is not None:
        return ("brigade" if match.group(1) == "brigade.py" else "land"), stripped[match.end():]
    return None


def _strip_comment(line):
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
            before = line[i - 1] if i > 0 else ""
            after = line[i + 1] if i + 1 < len(line) else ""
            if char == "|" and before.isalnum() and after.isalnum():
                buf.append(char)
                i += 1
            else:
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


def _walk_argv(tool, tokens, spec, source, line, strip_trailing_punct=False, flags_only=False):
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
                if "=" not in token and spec.flags[name]:
                    if i + 1 < count and not _clean_token(tokens[i + 1], strip_trailing_punct=strip_trailing_punct).startswith("--"):
                        i += 1
            else:
                errors.append(f"{source}:{line}: unknown {tool} flag {name}")
        elif token.startswith("-") or flags_only or _is_placeholder(token) or token == "":
            pass
        elif spec.subcommands:
            if token in spec.subcommands:
                spec = spec.subcommands[token]
            else:
                errors.append(f"{source}:{line}: unknown {tool} subcommand {token}")
                break
        i += 1
    return errors, spec


def find_cli_errors_with_counts(text, specs, source):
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
        if fence is None:
            opened = _fence_open(line)
            if opened is not None:
                fence = opened
                continue
        else:
            if _is_fence_close(line, fence[0], fence[1]):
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
        prose = _MD_LINK_RE.sub(lambda match: " " * len(match.group(0)), masked)
        detached_prose = prose
        commands = []
        consumed = set()

        def glue(gap_from, record_at, tool, base_spec, already_counted=False):
            for idx, span in enumerate(spans):
                if span.start() < gap_from or idx in consumed:
                    continue
                if line[gap_from : span.start()].strip() != "" or _as_command(span.group(2)) is not None:
                    return None
                segment_errors, resolved = _walk_argv(tool, _tokenize(span.group(2)), base_spec, source, lineno)
                errors.extend(segment_errors)
                if not already_counted:
                    counts[tool] += 1
                commands.append((record_at, tool, resolved))
                consumed.add(idx)
                return resolved
            return None

        def preceding(pos):
            best = None
            for entry in commands:
                if entry[0] < pos and (best is None or entry[0] >= best[0]):
                    best = entry
            return best

        for idx, span in enumerate(spans):
            segments = _split_segments(span.group(2))
            if len(segments) == 1:
                found = _as_command(segments[0])
                if found is not None and found[1].strip() == "":
                    glue(span.end(), span.start(), found[0], specs[found[0]])
                    continue
            last_resolved = None
            for segment in segments:
                found_segment = _as_command(segment)
                if found_segment is None:
                    continue
                segment_tool, segment_rest = found_segment
                segment_errors, resolved = _walk_argv(segment_tool, _tokenize(segment_rest), specs[segment_tool], source, lineno)
                errors.extend(segment_errors)
                counts[segment_tool] += 1
                commands.append((span.start(), segment_tool, resolved))
                last_resolved = (segment_tool, resolved)
            if last_resolved is not None and last_resolved[1].subcommands:
                glue(span.end(), span.start(), last_resolved[0], last_resolved[1], already_counted=True)
        for match in _BARE_COMMAND_RE.finditer(prose):
            if prose[: match.start()].rstrip().endswith("["):
                continue
            tool = "brigade" if match.group(0) in ("$B", "brigade.py") else "land"
            stop = _SENTENCE_RE.search(prose, match.end())
            limit = stop.start() if stop else len(prose)
            chunk = _split_segments(prose[match.end() : limit])[0]
            end = match.end() + len(chunk)
            next_span = next((s for i, s in enumerate(spans) if i not in consumed and match.end() <= s.start() < end), None)
            walk_to = next_span.start() if next_span is not None else end
            segment_errors, resolved = _walk_argv(
                tool, _tokenize(prose[match.end() : walk_to]), specs[tool], source, lineno, strip_trailing_punct=True
            )
            errors.extend(segment_errors)
            counts[tool] += 1
            if next_span is not None and resolved.subcommands and glue(next_span.start(), match.start(), tool, resolved, already_counted=True) is not None:
                mask_end = next_span.start()
            else:
                if next_span is not None:
                    tail_errors, resolved = _walk_argv(
                        tool, _tokenize(prose[next_span.end() : end]), resolved, source, lineno, strip_trailing_punct=True
                    )
                    errors.extend(tail_errors)
                commands.append((match.start(), tool, resolved))
                mask_end = end
            detached_prose = detached_prose[: match.start()] + " " * (mask_end - match.start()) + detached_prose[mask_end:]
        for idx, span in enumerate(spans):
            if idx in consumed:
                continue
            body = span.group(2)
            if not body.strip().startswith("--") or _as_command(body) is not None:
                continue
            target = preceding(span.start())
            if target is None:
                continue
            flag_errors, _ = _walk_argv(target[1], _tokenize(body), target[2], source, lineno, flags_only=True)
            errors.extend(flag_errors)
        for flag_match in _BARE_FLAG_RE.finditer(detached_prose):
            target = preceding(flag_match.start())
            if target is None:
                continue
            name = flag_match.group(0)
            if name not in target[2].flags:
                errors.append(f"{source}:{lineno}: unknown {target[1]} flag {name}")
    flush_fenced()
    return errors, counts


def find_cli_errors(text, specs, source):
    errors, _ = find_cli_errors_with_counts(text, specs, source)
    return errors


def find_fragment_errors(text, pages, source):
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
            ("`$L status --repo x` puts a top-level flag after a subcommand", "--repo"),
            ("`land.py status --bogus` fails", "--bogus"),
            ("`$B status` prints one line. `$B fire --from-report x` misfiles", "--from-report"),
            ("`$B dish D1 --state dropped`. Rerun `$B brief` with `--state`.", "--state"),
            ("run $B bogus here", "bogus"),
            ("run $B ticket bogus here", "bogus"),
            ("run $L bogus here", "bogus"),
            ("run $L lease bogus here", "bogus"),
            ("run brigade.py bogus here", "bogus"),
            ("run land.py bogus here", "bogus"),
            ("```bash\n$B status | $B bogus\n```", "bogus"),
            ("```bash\n$B status \\\n  --bogus\n```", "--bogus"),
            ("```bash\nB=\"python3 <skills>/brigade/scripts/brigade.py --bogus\"\n```", "--bogus"),
            ("Run `$B status` with --bogus.", "--bogus"),
            ("Run `$L status` with `--repo`, then run `$L slot -- python3 scripts/check.py`.", "--repo"),
            ("Run $B `bogus`.", "bogus"),
            ("Run $B ticket `bogus`.", "bogus"),
            ("`echo hi; $B bogus`", "bogus"),
        ]
        for body, token in cases:
            with self.subTest(body=body):
                errors = find_cli_errors(body + "\n", specs, "planted.md")
                self.assertTrue(errors, body)
                self.assertTrue(any("planted.md:" in error and token in error for error in errors), errors)
        self.assertEqual(find_cli_errors("`$L --repo x status`\n", specs, "ok.md"), [])
        self.assertEqual(find_cli_errors("run $B --at /tmp status\n", specs, "ok.md"), [])
        self.assertEqual(find_cli_errors("run $L slot -- pytest --unknown\n", specs, "ok.md"), [])
        assignment_ok = '```bash\nB="python3 <skills>/brigade/scripts/brigade.py --help"\n```\n'
        self.assertEqual(find_cli_errors(assignment_ok, specs, "assign.md"), [])
        self.assertEqual(find_cli_errors("`$B ticket add --summary \"Fix land.py status\" --kind fix`\n", specs, "quoted.md"), [])
        self.assertEqual(find_cli_errors("`$L status; $L resume`\n", specs, "sequence.md"), [])
        self.assertEqual(find_cli_errors("Run `$B` `bogus`.\n", specs, "split.md"), ["split.md:1: unknown brigade subcommand bogus"])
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
            "brigade": _heading_slugs((ROOT / "docs/cli/brigade.md").read_text()),
            "land": _heading_slugs((ROOT / "docs/cli/land.md").read_text()),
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
