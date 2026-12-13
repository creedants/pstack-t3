"""Advisory Python test selection. Never import or run the inspected project."""

import ast
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


def imports(source, path):
    package = path.split("/")[:-1]
    names = set()
    for node in ast.walk(ast.parse(source, filename=path)):
        if isinstance(node, ast.Import):
            names.update(item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            prefix = package[:len(package) - node.level + 1] if node.level else []
            if node.module:
                prefix += node.module.split(".")
            for item in node.names:
                names.add(".".join(prefix + [item.name]))
    return sorted(names)


def read_cache(directory, root):
    if directory is None:
        return None, {}
    where = directory.resolve()
    if where.is_relative_to(root):
        raise ValueError("choose a private cache directory outside the checkout")
    where.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = where.stat()
    if info.st_mode & 0o077 or info.st_uid != os.getuid():
        raise ValueError("cache directory must be private and owned by this user")
    key = hashlib.sha256(os.fsencode(root)).hexdigest()
    path = where / f"imports-v1-{sys.version_info.minor}-{key}.json"
    if not path.is_symlink() and path.is_file():
        try:
            data = json.loads(path.read_bytes())
            if isinstance(data, dict):
                return path, data
        except (ValueError, RecursionError):
            pass
    return path, {}


def save_cache(path, entries):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        try:
            output.write(json.dumps(entries, sort_keys=True).encode())
            output.close()
            os.replace(output.name, path)
        finally:
            Path(output.name).unlink(missing_ok=True)


def suggest(git, changes, directory):
    result = {"first": [], "suiteRequired": True, "reused": 0}
    changes = {path for path in changes if path.endswith(".py")}
    if not changes:
        return result
    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
    cache, previous = read_cache(directory, root)
    files = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--full-name", ":/*.py")
    entries = {}
    modules = defaultdict(set)
    for raw in sorted(set(files.split(b"\0")) - {b""}):
        name = os.fsdecode(raw)
        path = root / name
        if not path.is_file() or path.resolve() != path:
            continue
        try:
            source = path.read_bytes()
            digest = hashlib.sha256(source).hexdigest()
            old = previous.get(name)
            if (isinstance(old, list) and len(old) == 2 and old[0] == digest
                    and isinstance(old[1], list) and all(isinstance(x, str) for x in old[1])):
                refs = old[1]
                result["reused"] += 1
            else:
                refs = imports(source, name)
        except (OSError, SyntaxError, ValueError, RecursionError):
            return result
        entries[name] = [digest, refs]
        module = name[:-3].removesuffix("/__init__").replace("/", ".")
        modules[module].add(name)
        modules[module.removeprefix("src.")].add(name)
    if cache and entries != previous:
        save_cache(cache, entries)
    if not changes <= entries.keys():
        return result
    reverse = defaultdict(set)
    for name, (_, refs) in entries.items():
        for ref in refs:
            while ref:
                for target in modules.get(ref, ()):
                    reverse[target].add(name)
                ref = ref.rpartition(".")[0]
    affected = set(changes)
    todo = list(changes)
    while todo:
        for dependent in reverse[todo.pop()] - affected:
            affected.add(dependent)
            todo.append(dependent)
    result["first"] = sorted(name for name in affected if Path(name).name.startswith("test_")
                             or name.endswith("_test.py"))
    return result
