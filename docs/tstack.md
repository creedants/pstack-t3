# Theo Browne’s tstack

Use [the ten upstream skills](../vendor/tstack/README.md#skills) for GitHub work. Try `$full-stop` if you want to review a ready PR yourself. Choose `$full-send` only when you want the agent to merge it. The pack also includes an automatic PR comment formatter.

## Install and remove

Run these commands from the pstack-t3 checkout. Add `--harness codex` or `--harness claude` to each command for one provider. Theo documents support for Codex and Claude Code. The installer can link the files for Grok and Cursor too.

```sh
python3 scripts/install.py --tstack --dry-run
python3 scripts/install.py --tstack --verify
python3 scripts/install.py doctor --tstack
```

Open a fresh thread to pick up the skills. Keep this checkout in place because the installer creates links. If a name conflicts, inspect the existing copy before proceeding. Remove only the managed tstack links with `python3 scripts/install.py uninstall --tstack`. Repeat any `--project` and `--harness` choices when checking or removing them.

The installer works offline. Using the workflows can require authenticated `gh`, Python 3 and access to other providers for `$council` and `$sol-loop`. Installing the files starts no agents and grants no permissions. Brigade keeps its own queue rules and pinned references.

## Source

[Theo Browne’s tstack at 1b7c50e](https://github.com/t3dotgg/tstack/tree/1b7c50ecfdd85154180fa0282a75a7f635ea451e) is included unchanged under its [MIT license](../vendor/tstack/LICENSE). The pstack sync updates only `vendor/pstack`.

For an update, review the upstream diff, including executable files. Replace the complete snapshot from a Git archive, update the source link and check the expected names in `scripts/_install/layout.py`. Confirm `git rev-parse HEAD:vendor/tstack` matches the upstream commit’s tree after committing. The current tree is `9ce1e8abc96c43a6e0523177213dbe68db59bc28`.
