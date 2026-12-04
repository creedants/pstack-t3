"""Check command examples in the three brigade and landing skill files and their generated copies.

Use the real argparse parsers for command names and long options. Compare CLI
reference links with headings in the generated pages. Detached --flag tokens in
prose or standalone code spans bind only to the immediately preceding recognized
invocation in the same sentence, unless -- already ended option parsing.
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
    ended = False
    i = 0
    count = len(tokens)
    while i < count:
        token = _clean_token(tokens[i], strip_trailing_punct=strip_trailing_punct)
        if token == "--":
            ended = True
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
                ended = True
                break
        i += 1
    return errors, spec, ended


def _split_sentences(line):
 m=_SPAN_RE.sub(lambda x:" "*len(x.group(0)),line)
 m=_MD_LINK_RE.sub(lambda x:" "*len(x.group(0)),m)
 c=[0]
 for t in _SENTENCE_RE.finditer(m):
  c.append(t.end())
 c.append(len(line))
 return [line[c[i]:c[i+1]] for i in range(len(c)-1) if line[c[i]:c[i+1]]!=""]


def _sentence_pieces(s):
 o=[]
 p=0
 for t in _SPAN_RE.finditer(s):
  r=s[p:t.start()]
  if r!="":
   o.append(("prose",_MD_LINK_RE.sub(lambda x:" "*len(x.group(0)),r)))
  o.append(("code",t.group(2)))
  p=t.end()
 q=s[p:]
 if q!="":
  o.append(("prose",_MD_LINK_RE.sub(lambda x:" "*len(x.group(0)),q)))
 return o


def find_cli_errors_with_counts(text, specs, source):
 errors=[]
 counts={"brigade":0,"land":0}
 fence=None
 pl=None
 pb=""
 def flush_fenced():
  nonlocal pl,pb
  if not pb:
   return
  for segment in _split_segments(pb):
   f=_as_command(segment)
   if f is None:
    continue
   t,r=f
   e,_,_=_walk_argv(t,_tokenize(r),specs[t],source,pl)
   errors.extend(e)
   counts[t]+=1
  pl=None
  pb=""
 def _consume_continuations(pieces, idx, tool, spec, ended, lineno):
  while not ended:
   if idx<len(pieces) and pieces[idx][0]=="prose" and pieces[idx][1].strip()=="" and idx+1<len(pieces) and pieces[idx+1][0]=="code":
    c=idx+1
    s=2
   elif idx<len(pieces) and pieces[idx][0]=="code":
    c=idx
    s=1
   else:
    break
   b=pieces[c][1]
   g=_split_segments(b)
   if not g:
    idx+=s
    continue
   if _as_command(g[0]) is not None:
    break
   e,spec,ended=_walk_argv(tool,_tokenize(g[0]),spec,source,lineno)
   errors.extend(e)
   idx+=s
   if len(g)>1:
    for r in g[1:]:
     f=_as_command(r)
     if f is None:
      continue
     t2,r2=f
     e2,s2,d2=_walk_argv(t2,_tokenize(r2),specs[t2],source,lineno)
     errors.extend(e2)
     counts[t2]+=1
     tool,spec,ended=t2,s2,d2
    break
  return tool,spec,ended,idx
 for lineno,line in enumerate(text.splitlines(),1):
  if fence is None:
   o=_fence_open(line)
   if o is not None:
    fence=o
    continue
  else:
   if _is_fence_close(line,fence[0],fence[1]):
    flush_fenced()
    fence=None
    continue
   v=_strip_comment(line).rstrip()
   if pl is None:
    pl=lineno
   if v.endswith("\\"):
    pb+=v[:-1]+" "
    continue
   pb+=v
   flush_fenced()
   continue
  for sentence in _split_sentences(line):
   pieces=_sentence_pieces(sentence)
   active=None
   i=0
   while i<len(pieces):
    kind,txt=pieces[i]
    if kind=="code":
     segs=_split_segments(txt)
     hit=False
     for seg in segs:
      f=_as_command(seg)
      if f is None:
       continue
      hit=True
      t2,r2=f
      e2,s2,d2=_walk_argv(t2,_tokenize(r2),specs[t2],source,lineno)
      errors.extend(e2)
      counts[t2]+=1
      active=(t2,None if d2 else s2)
     last=bool(segs) and _as_command(segs[-1]) is not None
     if hit and last and active is not None and active[1] is not None:
      t3,s3,d3,ni=_consume_continuations(pieces,i+1,active[0],active[1],False,lineno)
      active=(t3,None if d3 else s3)
      i=ni
     elif not hit and txt.strip().startswith("--"):
      if active is not None and active[1] is not None:
       e2,s2,d2=_walk_argv(active[0],_tokenize(txt),active[1],source,lineno,flags_only=True)
       errors.extend(e2)
       if d2:
        active=(active[0],None)
      i+=1
     else:
      i+=1
    else:
     pos=0
     adv=None
     while True:
      cm=_BARE_COMMAND_RE.search(txt,pos)
      fm=_BARE_FLAG_RE.search(txt,pos)
      if cm is None and fm is None:
       break
      if fm is not None and (cm is None or fm.start()<cm.start()):
       n=fm.group(0)
       if active is not None and active[1] is not None and n not in active[1].flags:
        errors.append(f"{source}:{lineno}: unknown {active[0]} flag {n}")
       pos=fm.end()
       continue
      t2="brigade" if cm.group(0) in ("$B","brigade.py") else "land"
      nx=_BARE_COMMAND_RE.search(txt,cm.end())
      end=nx.start() if nx else len(txt)
      seg0=_split_segments(txt[cm.end():end])[0]
      e2,s2,d2=_walk_argv(t2,_tokenize(seg0),specs[t2],source,lineno,strip_trailing_punct=True)
      errors.extend(e2)
      counts[t2]+=1
      if end==len(txt) and not d2:
       t3,s3,d3,ni=_consume_continuations(pieces,i+1,t2,s2,d2,lineno)
       if ni>i+1 and not d3 and ni<len(pieces) and pieces[ni][0]=="prose":
        trail=pieces[ni][1]
        nx2=_BARE_COMMAND_RE.search(trail)
        trunc=trail[:nx2.start()] if nx2 else trail
        lead=_split_segments(trunc)[0] if trunc else ""
        e3,s3,d3=_walk_argv(t3,_tokenize(lead),s3,source,lineno,strip_trailing_punct=True)
        errors.extend(e3)
        rest=trail[len(lead):]
        if rest=="":
         ni+=1
        else:
         pieces[ni]=("prose",rest)
       active=(t3,None if d3 else s3)
       adv=ni
       break
      active=(t2,None if d2 else s2)
      pos=end
     if adv is None:
      i+=1
     else:
      i=adv
 flush_fenced()
 return errors,counts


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
        ]
        for body, token in cases:
            with self.subTest(body=body):
                errors = find_cli_errors(body + "\n", specs, "planted.md")
                self.assertTrue(errors, body)
                self.assertTrue(any("planted.md:" in error and token in error for error in errors), errors)
        for body in (
            "`$L --repo x status`",
            "run $B --at /tmp status",
            "run $L slot -- pytest --unknown",
            '```bash\nB="python3 <skills>/brigade/scripts/brigade.py --help"\n```',
            "`$B ticket add --summary \"Fix land.py status\" --kind fix`",
            "`$L status; $L resume`",
            "```bash\n$B status|grep x\n```",
            "Run `$L slot --` and then pytest with --unknown.",
            "Run `$L slot -- pytest` with `--unknown`.",
            "Run $L slot `--` pytest --quiet",
            "Run $L slot `--` `pytest --quiet`",
            "Run `$L slot` `--` pytest --quiet",
            "**Refill.** The worker cap is a target, not only a ceiling. After every merge, every passed review, every dropped dish, every liveness check, and every intake run, run `$B startable` in the same turn, before ending it. Take the first ticket line that says `startable`. Fire one dish per steps 3 and 4 with that ticket, every ticket printed as `rides with` it, and `--paths` set to the paths on its line. Pass --doc-item when the line shows --doc-item. Run `$B startable` again and repeat until no ticket line says `startable` or a `fire` is refused. Fire nothing that prints `below auto-start`, `decision for the owner`, or `held back` unless the user says so. For a ticket printed as `unknown, no paths recorded`, run `$B ticket paths` once, or record its files with `$B ticket set T<n> --paths <comma-separated files and directories>`, then read `$B startable` again.",
        ):
            with self.subTest(ok=body):
                self.assertEqual(find_cli_errors(body + "\n", specs, "ok.md"), [])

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
