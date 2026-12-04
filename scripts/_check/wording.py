import ast
import re
from pathlib import Path

LIBRARY_SENTENCES = (
    "invalid choice",
    "the following arguments are required",
    "unrecognized arguments",
    "expected one argument",
)
EXEMPT_FUNCTION = "assert_refused_choice"
EXEMPT_FILE = "test_check.py"
EXEMPT_METHOD_PREFIX = "test_library_wording"

LONG_DASH_FILES = ("AGENTS.md", "CONTRIBUTING.md", "t3/runtime.md", "t3/setup.md")
LONG_DASH_DIRS = ("docs", "t3/added", "t3/agents")
LONG_DASH_SKIP = ("docs/changelog", "docs/skills.md")
LONG_DASH_SUFFIXES = (".md", ".py")
EN_DASH_RANGE = re.compile(r"(?<=\d)\u2013(?=\d)")


def _docstring_statement(node):
    body = getattr(node, "body", None)
    if not body:
        return None
    first = body[0]
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
        return first
    return None


def _ast_list(value):
    if isinstance(value, ast.AST):
        yield value
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, ast.AST):
                yield item


def _library_strings(node, stack):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for field, value in ast.iter_fields(node):
            if field == "body":
                continue
            for child in _ast_list(value):
                yield from _library_strings(child, stack)
        inner = (*stack, node.name)
        skipped = _docstring_statement(node)
        for statement in node.body:
            if statement is not skipped:
                yield from _library_strings(statement, inner)
        return
    if isinstance(node, (ast.Module, ast.ClassDef)):
        for field, value in ast.iter_fields(node):
            if field == "body":
                continue
            for child in _ast_list(value):
                yield from _library_strings(child, stack)
        skipped = _docstring_statement(node)
        for statement in node.body:
            if statement is not skipped:
                yield from _library_strings(statement, stack)
        return
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            yield node, stack
        return
    for child in ast.iter_child_nodes(node):
        yield from _library_strings(child, stack)


def _library_allowed(path, stack):
    if EXEMPT_FUNCTION in stack:
        return True
    nearest = stack[-1] if stack else ""
    return path.name == EXEMPT_FILE and nearest.startswith(EXEMPT_METHOD_PREFIX)


def library_wording_findings(tests_dir):
    """Report a string literal under tests_dir that contains one of argparse's own sentences.

    The sentences are invalid choice, the following arguments are required,
    unrecognized arguments, and expected one argument. The formatting of argparse's choice list differs
    between Python 3.10 and 3.12. A comment is not a finding, because it is
    not in the syntax tree. The docstring, meaning the first string statement
    of a module, class, function, or async function, is not a finding. A later
    bare string statement is a finding. A string is allowed when an enclosing
    function is named assert_refused_choice. It is also allowed when the file
    name is test_check.py and the nearest enclosing function name starts with
    test_library_wording. A module-level constant in test_check.py is still
    checked. A helper in that file whose name does not start with
    test_library_wording is still checked. The allowance is the function name,
    not a line number. An unreadable or unparseable Python file is a finding
    that names the exception type. An empty list means nothing matched.
    """
    tests_dir = Path(tests_dir)
    findings = []
    files = sorted(
        (path for path in tests_dir.rglob("*.py") if path.is_file()),
        key=lambda path: path.relative_to(tests_dir).as_posix(),
    )
    for path in files:
        rel = path.relative_to(tests_dir.parent).as_posix()
        try:
            tree = ast.parse(path.read_text(), str(path))
        except (OSError, ValueError, SyntaxError, UnicodeDecodeError) as error:
            findings.append(
                f"{rel}: could not be read or parsed, so argparse wording was not checked: {type(error).__name__}"
            )
            continue
        for node, stack in _library_strings(tree, ()):
            if _library_allowed(path, stack):
                continue
            for sentence in LIBRARY_SENTENCES:
                if sentence in node.value:
                    findings.append(
                        f"{rel}:{node.lineno}: contains the argparse phrase {sentence!r}. "
                        "Assert the exit status and the words this project wrote, or call assert_refused_choice"
                    )
    return findings


def long_dash_findings(repo):
    """Report an em dash or an en dash used as a dash in prose that pstack-t3 writes.

    The scanned paths are AGENTS.md, CONTRIBUTING.md, t3/runtime.md, and
    t3/setup.md when each is a file, plus every file under docs, t3/added,
    and t3/agents whose suffix is .md or .py, recursively. A path with a
    __pycache__ part is skipped. A path equal to docs/changelog or docs/skills.md,
    or under either as a directory prefix, is skipped. A line holding an em dash
    yields one finding. A line whose text still holds an en dash after every
    digit en dash digit sequence is removed yields one finding. An en dash
    between two digits is a numeric range and is not reported. Each file is read
    as UTF-8 with errors replaced. Findings name the path relative to repo in
    POSIX form and the line number, sorted by path then line. docs/changelog is
    history, and docs/skills.md is written by scripts/catalog.py from skills/,
    so a dash there is a copy of a generated skill description or playbook
    summary, not prose pstack-t3 writes. The sources that feed it are scanned
    where pstack-t3 owns them, in t3/setup.md, t3/runtime.md, and t3/added, and
    exempt where upstream owns them, in t3/overrides and vendor. An empty list
    means nothing matched.
    """
    repo = Path(repo)
    paths = set()
    for name in LONG_DASH_FILES:
        path = repo / name
        if path.is_file():
            paths.add(path)
    for name in LONG_DASH_DIRS:
        base = repo / name
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts:
                continue
            if path.suffix not in LONG_DASH_SUFFIXES:
                continue
            paths.add(path)
    findings = []
    for path in sorted(paths, key=lambda item: item.relative_to(repo).as_posix()):
        rel = path.relative_to(repo).as_posix()
        if any(rel == skip or rel.startswith(skip + "/") for skip in LONG_DASH_SKIP):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            if "\u2014" in line:
                findings.append(f"{rel}:{number}: holds an em dash (U+2014)")
            if "\u2013" in EN_DASH_RANGE.sub("", line):
                findings.append(f"{rel}:{number}: holds an en dash (U+2013) outside a numeric range")
    return findings
