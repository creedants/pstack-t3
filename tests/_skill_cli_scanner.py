"""CLI command and fragment scanner for brigade and landing skill files."""

import argparse
import re
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SCRIPTS = str(ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import cli_reference  # noqa: E402
from _check.fragments import _fence_open, _is_fence_close  # noqa: E402


@dataclass
class CommandSpec:
    flags: dict = field(default_factory=dict)
    subcommands: dict = field(default_factory=dict)


def build_spec(parser):
    flags, subcommands = {}, {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            subcommands.update({name: build_spec(child) for name, child in action.choices.items()})
        else:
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
_OPT_TOKEN_RE = re.compile(r"[\[(]?--[A-Za-z0-9][A-Za-z0-9-]*")
_CHOICE_VAL_RE = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9_-]*=)?[A-Za-z0-9][A-Za-z0-9_-]*(?:\|[A-Za-z0-9][A-Za-z0-9_-]*)*")
_OPT_EQ_CHOICE_RE = re.compile(r"[\[(]?--[A-Za-z0-9][A-Za-z0-9-]*=[A-Za-z0-9][A-Za-z0-9_-]*(?:\|[A-Za-z0-9][A-Za-z0-9_-]*)*")
_RIGHT_ARM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?=$|[\s|\[\]),;]|\.(?=$|\s))")


def _as_command(text):
    stripped = text.strip()
    assigned = _ASSIGN_RE.match(stripped)
    if assigned is not None:
        stripped = assigned.group(2).strip()
    for pattern, brigade_token in ((_ALIAS_RE, "B"), (_SCRIPT_RE, "brigade.py")):
        match = pattern.match(stripped)
        if match is not None:
            return ("brigade" if match.group(1) == brigade_token else "land"), stripped[match.end() :]
    return None


def _strip_comment(line):
    quote = None
    for i, char in enumerate(line):
        if quote:
            quote = None if char == quote else quote
        elif char in ("'", '"'):
            quote = char
        elif char == "#":
            return line[:i]
    return line


def _is_choice_bar(line, i, buf):
    if not buf or buf[-1].isspace() or _RIGHT_ARM_RE.match(line, i + 1) is None:
        return False
    words = "".join(buf).split()
    if not words:
        return False
    cur = words[-1]
    if _OPT_EQ_CHOICE_RE.fullmatch(cur) is not None:
        return True
    return len(words) >= 2 and _OPT_TOKEN_RE.fullmatch(words[-2]) is not None and _CHOICE_VAL_RE.fullmatch(cur) is not None


def _split_segments(line):
    # Keep a tight bare-word | inside a --flag value (--opt a|b or --opt=a|b); split every other | as a shell pipe.
    parts, buf, quote, i = [], [], None, 0
    while i < len(line):
        char = line[i]
        if quote:
            buf.append(char)
            quote = None if char == quote else quote
            i += 1
        elif char in ("'", '"'):
            quote = char
            buf.append(char)
            i += 1
        elif line[i : i + 2] in ("&&", "||"):
            parts.append("".join(buf))
            buf = []
            i += 2
        elif char == ";" or (char == "|" and not _is_choice_bar(line, i, buf)):
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(char)
            i += 1
    parts.append("".join(buf))
    return parts


def _tokenize(segment):
    try:
        tokens = shlex.split(segment, posix=True)
    except ValueError:
        tokens = segment.split()
    glued, buf = [], None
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


def _clean_token(token, strip_punct=False):
    if token.startswith("["):
        token = token[1:]
    if token.endswith("]") and not token.startswith("<"):
        token = token[:-1]
    return token.rstrip(".,;:)") if strip_punct else token


def _mask(pattern, text, ch=" "):
    return pattern.sub(lambda m: ch * len(m.group(0)), text)


def _split_sentences(line):
    masked = _mask(_MD_LINK_RE, _mask(_SPAN_RE, line, "x"), "x")
    cuts = [0, *(m.end() for m in _SENTENCE_RE.finditer(masked)), len(line)]
    return [line[cuts[i] : cuts[i + 1]] for i in range(len(cuts) - 1) if cuts[i] < cuts[i + 1]]


def _sentence_pieces(sentence):
    pieces, pos = [], 0
    for match in _SPAN_RE.finditer(sentence):
        if match.start() > pos:
            pieces.append(("prose", _mask(_MD_LINK_RE, sentence[pos : match.start()])))
        pieces.append(("code", match.group(2)))
        pos = match.end()
    if pos < len(sentence):
        pieces.append(("prose", _mask(_MD_LINK_RE, sentence[pos:])))
    return pieces


class _Scanner:
    def __init__(self, specs, source):
        self.specs = specs
        self.source = source
        self.errors = []
        self.counts = {"brigade": 0, "land": 0}

    def _walk_argv(self, tool, tokens, spec, lineno, strip_punct=False, flags_only=False):
        ended, i, count = False, 0, len(tokens)
        while i < count:
            token = _clean_token(tokens[i], strip_punct)
            if token == "--":
                ended = True
                break
            if token.startswith("--"):
                name = token.split("=", 1)[0]
                if name in spec.flags:
                    if "=" not in token and spec.flags[name] and i + 1 < count:
                        if not _clean_token(tokens[i + 1], strip_punct).startswith("--"):
                            i += 1
                else:
                    self.errors.append(f"{self.source}:{lineno}: unknown {tool} flag {name}")
            elif token.startswith("-") or flags_only or token.startswith("<") or token in ("", "..."):
                pass
            elif spec.subcommands:
                if token in spec.subcommands:
                    spec = spec.subcommands[token]
                else:
                    self.errors.append(f"{self.source}:{lineno}: unknown {tool} subcommand {token}")
                    ended = True
                    break
            i += 1
        return spec, ended

    def _walk_segments(self, segments, lineno):
        active, hit, last_cmd = None, False, False
        for segment in segments:
            found = _as_command(segment)
            last_cmd = found is not None
            if not last_cmd:
                continue
            hit = True
            tool, rest = found
            spec, ended = self._walk_argv(tool, _tokenize(rest), self.specs[tool], lineno)
            self.counts[tool] += 1
            active = (tool, None if ended else spec)
        return hit, last_cmd, active

    def _consume_continuations(self, pieces, idx, tool, spec, ended, lineno):
        while not ended and idx < len(pieces):
            code_idx = idx + 1 if pieces[idx][0] == "prose" and not pieces[idx][1].strip() else idx
            if code_idx >= len(pieces) or pieces[code_idx][0] != "code":
                break
            segments = _split_segments(pieces[code_idx][1])
            if _as_command(segments[0]) is not None:
                break
            spec, ended = self._walk_argv(tool, _tokenize(segments[0]), spec, lineno)
            idx = code_idx + 1
            if len(segments) > 1:
                _, _, tail = self._walk_segments(segments[1:], lineno)
                if tail is not None:
                    tool, spec = tail
                    ended = spec is None
                break
        return tool, spec, ended, idx

    def _walk_prose_lead(self, text, start, tool, spec, lineno):
        nxt = _BARE_COMMAND_RE.search(text, start)
        lead = _split_segments(text[start : nxt.start() if nxt else len(text)])[0]
        spec, ended = self._walk_argv(tool, _tokenize(lead), spec, lineno, strip_punct=True)
        return spec, ended, start + len(lead)

    def _scan_sentence(self, sentence, lineno):
        pieces, active, i = _sentence_pieces(sentence), None, 0
        while i < len(pieces):
            kind, text = pieces[i]
            i += 1
            if kind == "code":
                hit, last_cmd, span_active = self._walk_segments(_split_segments(text), lineno)
                if hit:
                    active = span_active
                    if last_cmd and active and active[1] is not None:
                        tool, spec, ended, i = self._consume_continuations(pieces, i, active[0], active[1], False, lineno)
                        active = (tool, None if ended else spec)
                elif text.strip().startswith("--") and active and active[1] is not None:
                    _, ended = self._walk_argv(active[0], _tokenize(text), active[1], lineno, flags_only=True)
                    if ended:
                        active = (active[0], None)
                continue
            pos = 0
            while pos < len(text):
                cmd = _BARE_COMMAND_RE.search(text, pos)
                flag = _BARE_FLAG_RE.search(text, pos)
                if cmd is None and flag is None:
                    break
                if flag is not None and (cmd is None or flag.start() < cmd.start()):
                    name = flag.group(0)
                    if active and active[1] is not None and name not in active[1].flags:
                        self.errors.append(f"{self.source}:{lineno}: unknown {active[0]} flag {name}")
                    pos = flag.end()
                    continue
                tool = "brigade" if cmd.group(0) in ("$B", "brigade.py") else "land"
                spec, ended, seg_end = self._walk_prose_lead(text, cmd.end(), tool, self.specs[tool], lineno)
                self.counts[tool] += 1
                if seg_end == len(text) and not ended:
                    before = i
                    tool, spec, ended, i = self._consume_continuations(pieces, i, tool, spec, ended, lineno)
                    if i > before and not ended and i < len(pieces) and pieces[i][0] == "prose":
                        trail = pieces[i][1]
                        spec, ended, lead_end = self._walk_prose_lead(trail, 0, tool, spec, lineno)
                        if lead_end == len(trail):
                            i += 1
                        else:
                            pieces[i] = ("prose", trail[lead_end:])
                    active = (tool, None if ended else spec)
                    break
                active = (tool, None if ended else spec)
                pos = seg_end

    def scan(self, text):
        fence, pending_line, pending_buf = None, None, ""

        def flush():
            nonlocal pending_line, pending_buf
            if pending_buf:
                self._walk_segments(_split_segments(pending_buf), pending_line)
                pending_line, pending_buf = None, ""

        for lineno, line in enumerate(text.splitlines(), 1):
            if fence is None:
                opened = _fence_open(line)
                if opened is not None:
                    fence = opened
                    continue
            else:
                if _is_fence_close(line, fence[0], fence[1]):
                    flush()
                    fence = None
                    continue
                stripped = _strip_comment(line).rstrip()
                if pending_line is None:
                    pending_line = lineno
                if stripped.endswith("\\"):
                    pending_buf += stripped[:-1] + " "
                    continue
                pending_buf += stripped
                flush()
                continue
            for sentence in _split_sentences(line):
                self._scan_sentence(sentence, lineno)
        flush()
        return self.errors, self.counts


def find_cli_errors_with_counts(text, specs, source):
    return _Scanner(specs, source).scan(text)


def find_cli_errors(text, specs, source):
    return find_cli_errors_with_counts(text, specs, source)[0]


def find_fragment_errors(text, pages, source):
    errors = []
    for match in _LINK_RE.finditer(text):
        page, fragment = match.group(1), match.group(2)
        if fragment and fragment[1:] not in pages[page]:
            lineno = text.count("\n", 0, match.start()) + 1
            errors.append(f"{source}:{lineno}: unknown docs/cli/{page}.md fragment #{fragment[1:]}")
    return errors
