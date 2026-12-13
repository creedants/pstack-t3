# Contributing

Issues and pull requests are welcome.

## Where changes go

- **A skill behaves wrong in T3.** Change its port in `t3/overrides/`, or `t3/runtime.md` if the problem is how pstack maps onto T3's tools. Never edit `skills/` or `vendor/` by hand. `skills/` is generated, and `vendor/pstack` must stay byte-identical to upstream.
- **The engineering content itself (a playbook step, a principle, a rubric).** That belongs upstream in [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack). pstack-t3 picks it up on the next sync.
- **Installer or roles resolver.** `scripts/install.py` and `t3/scripts/roles.py`, with a test in `tests/`.

[AGENTS.md](AGENTS.md) has the porting rules. Agents working on this repo should read it first.

## For an outside contributor

The full suite is slow in one process. While you work, run the module you changed, then `python3 -m unittest tests.test_pstack_t3`, `python3 scripts/build.py`, and `python3 scripts/check.py`. CI runs the suite in parts with `PSTACK_TEST_REAL_PROCESS=1`.

An outside pull request is ported into a reviewed branch. That branch credits the author with a `Co-authored-by` trailer. The original pull request is then closed rather than merged.

## Before you open a PR

```bash
pip install pyyaml
python3 scripts/build.py
PSTACK_TEST_REAL_PROCESS=1 python3 scripts/run_tests.py -j 8
```

`scripts/run_tests.py` runs the tests under `tests/` in separate processes and prints one report. It treats the tests as trusted code, and `python3 scripts/run_tests.py --help` says what a run that exits 0 guarantees. `-j N` sets the largest number of worker processes that run at once. `python3 -m unittest discover -s tests` runs the same tests in one process.

CI sets `PSTACK_TEST_REAL_PROCESS=1` for every test part on pull requests and pushes to main. `tests.in_process.invoke` reads this value from the process environment and starts a real interpreter when it is `1`. Run `PSTACK_TEST_REAL_PROCESS=1 python3 scripts/run_tests.py` to use this mode locally.

Commit the regenerated `skills/` with your change. For a user-facing change, add one fragment under `changes/`. The file name is the branch name with `%` encoded as `%25` and `/` encoded as `%2F`, then `.md`. Encode `%` before `/`. Branch `pstack-t3/d50` writes `changes/pstack-t3%2Fd50.md`. The file holds markdown bullets only. A bullet starts with `- `. Indent a continuation line under that bullet. A branch reused before the release adds its next bullet to the same file. CI fails if `skills/` does not match what the build produces.

Edit `README.md` or `docs/guide.md` only when the ticket is about those files, or when the change removes or renames something they name. Otherwise list the doc edit under follow-ups. Those notes become one docs change.

If you changed a skill's behavior, run it in a real T3 thread and say in the PR which provider led and what it did.

## Syncing upstream

Before you sync, see what upstream changed. This reads upstream in a temporary clone and writes nothing in the checkout.

```bash
python3 scripts/sync_upstream.py --check
```

It prints `up to date (<commit>)` when upstream is at the pinned commit. Otherwise it prints the new commit and one row for each changed, added, or removed path under `pstack/`. Each row ends with what pstack-t3 does with that path, which is `overridden by <file under t3/>`, `dropped by t3/removed.txt`, `ships unchanged`, or `not shipped`. Add `--json` for one JSON object a script can read, `--ref` to read a branch, tag, or commit, and `--repository` to read another upstream. A git or network failure exits 1 with git's error.

Then sync.

```bash
python3 scripts/sync_upstream.py
```

The build then lists each override whose upstream file changed. Re-port each one against the new upstream text, then run `python3 scripts/build.py --update-lock`.

To merge first, run `python3 scripts/sync_upstream.py --merge`. For each override whose upstream file changed it either writes a clean three-way merge or leaves the override as it is and names it. Add `--dry-run` to write nothing in the checkout. Add `--conflicts <dir>` to also write git's conflict-marked merge of each override whose merge conflicts under `<dir>`, a path outside the checkout that does not exist yet. Review each merged override before `python3 scripts/build.py --update-lock`.

## Releasing

Use `--major` only for an explicitly approved major version. It accepts exactly the next X.0.0 and keeps the stable check and notes requirements. Rehearse with `python3 scripts/release.py 1.0.0 --major --dry-run --notes-file docs/upgrade-1.0.md` before the first major release. Ordinary releases still use fragment kinds.

See `python3 scripts/release.py --help` for flags. Read the script's error message if it refuses a run.

A kill that cannot be caught, or power loss, can leave a partial run. To undo release changes before committing, rerun `python3 scripts/release.py --dry-run X.Y.Z` with the same version. The refusal prints the undo command.

```bash
python3 scripts/release.py --dry-run X.Y.Z
python3 scripts/release.py X.Y.Z --notes-file <release notes file>
```

1. Run the stable check. On the latest stable T3 Code release, run `setup-pstack` and one small real item. Record `Stable check: T3 Code <version> passed` in the release notes file, with the version you ran. A real run refuses without that record.
2. Run it for real with `--notes-file <release notes file>`. Use a readable UTF-8 file.
3. Use the printed `git add` command to stage the release changes. Commit them in one commit.
4. Tag `vX.Y.Z` on the commit that lands on main, and push the tag.
5. Run `gh release create vX.Y.Z --notes-file <release notes file>`.

The script orders the fragments by the commit that added each one. It reads the output of this command.

```bash
git log --reverse --diff-filter=A --no-renames --no-show-signature -z --format=%x01 --name-only -- changes/
```

Cut a release after each upstream sync and any user-facing fix.
