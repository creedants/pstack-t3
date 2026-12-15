# Theo Browne’s tstack

Use [Theo’s ten skills](../vendor/tstack/README.md#skills) for GitHub work. Try `$full-stop` if you want to review a ready PR yourself. Choose `$full-send` only when you want the agent to merge it. The pack also includes an automatic PR comment formatter.

## Shipping with Astra

Ask GPT-6.3 Astra to `full stop` to prepare a PR or `full send` to merge after the gate passes. The current agent implements and verifies the change. The pack never changes the active model. Both workflows [check the final diff](../packs/tstack/skills/full-send/review.md) with one independent reviewer by default. They reuse a matching approval when possible. A changed diff needs fresh review.

T3 selects another provider first, then a different model, then a fresh session of the same model if permitted. A missing required reviewer blocks readiness. Ask for `sol-loop` to require Sol or `council` for three providers. Neither runs automatically. Reviewer calls use provider allowances.

## Install and remove

Run these commands from the pstack-t3 checkout. Add `--harness codex` or `--harness claude` to each command for one provider. Theo documents support for Codex and Claude Code. The installer can link the files for Grok and Cursor too.

```sh
python3 scripts/install.py --tstack --dry-run
python3 scripts/install.py --tstack --verify
python3 scripts/install.py doctor --tstack
```

Open a fresh thread to pick up the skills. Keep this checkout in place because the installer creates links. If a name conflicts, inspect the existing copy before proceeding. Remove only the managed tstack links with `python3 scripts/install.py uninstall --tstack`. Repeat any `--project` and `--harness` choices when checking or removing them.

For Theo’s original workflow use `--tstack-upstream` instead of `--tstack` on every command. The packs use the same ten names. Choose one per scope and provider. If you installed before the Astra adaptation, your links still use the original workflow. To switch, run `python3 scripts/install.py uninstall --tstack-upstream` with your previous scope and harness, then install with `--tstack --verify`. Inspect conflicts before replacing anything.

The installer works offline. Using the workflows can require authenticated `gh`, Python 3 and access to other providers for `$council` and `$sol-loop`. Installing the files starts no agents and grants no permissions. Brigade keeps its own queue rules and pinned references.

## Source

[Theo Browne’s tstack at b4260d8](https://github.com/t3dotgg/tstack/tree/b4260d887cf22bd26617cdf86847138577d46414) is included unchanged under its [MIT license](../vendor/tstack/LICENSE). The pstack sync updates only `vendor/pstack`.

The adapted pack links seven skills directly to the snapshot. `scripts/render_tstack.py` adds independent review before opening a PR and requires approval of the final diff in both `full-send` and `full-stop`. The upstream workflows now run separately and neither calls `sol-loop` automatically. The review policy lives in `packs/tstack/skills/full-send/review.md`. The renderer also keeps two safeguards upstream dropped. `full-stop` stops and reports a blocker when it cannot prevent automatic merging. `sol-loop` leaves scoped files untouched while review runs. `tests/test_sync_tstack.py` fails if an update loses either one.

For an update, review the upstream diff, including executable files. Replace the complete snapshot from a Git archive, update the source link and check the expected names in `scripts/_install/layout.py`. Run `python3 scripts/render_tstack.py` and `python3 -m unittest tests.test_sync_tstack tests.install_tests.test_fresh`. Inspect the generated shipping instructions and update pack links if skills changed. Confirm `git rev-parse HEAD:vendor/tstack` matches the upstream commit’s tree after committing. The current tree is `639eaa6faa98cb2196a4c3ebfb7caffeb9350594`.
