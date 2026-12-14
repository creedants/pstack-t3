# pstack-t3

Use your agent directly for routine work. No setup, planning command or memory search is required. Ask for `$pstack-run` when you need a commit receipt, an independent review or a recoverable handoff.

## Quick start

From this checkout run `python3 scripts/install.py --verify`. Open a new T3 thread. A fresh install gives each provider five starting points. Use `--harness codex` to select just one.

| When you need to | Ask for |
| --- | --- |
| Turn a rough idea into a focused task | `$sharpen` |
| Understand an unfamiliar code path | `$how` |
| Verify a change or hand off work | `$pstack-run` |
| Check what else could break | `$blast-radius` |
| Pick up a previous investigation | `$recall` |

> $pstack-run Check this change against main. Tell me what passed, what remains unverified and whether it needs review. Keep it local.

For a simple handoff, leave the commit, check results and next step. For work with a shared budget or dependencies, use [persistent objectives](skills/pstack-run/objectives.md). See the [matched comparisons](docs/engineering-evidence.md) for the measured tradeoffs.

## Optional workflows

For one task, ask your agent to read `skills/<name>/SKILL.md` or `packs/tstack/skills/<name>/SKILL.md` in this checkout. This leaves the picker unchanged.

Add a skill to the picker with `python3 scripts/install.py --skill swarm --verify`. Repeat `--skill` to add more. Run `python3 scripts/install.py --full --verify` for [all 66 skills](docs/skills.md), including model setup, multi-model review, parallel workers and [project coordinators](docs/first-coordinator.md). Updates retain your extras. Repeat `--full` to include newly added skills. See the [guide](docs/guide.md#1-install-two-minutes) for switching back.

Install [Theo Browne’s ten tstack skills](docs/tstack.md) separately with `python3 scripts/install.py --tstack --verify`. Astra can now run `full-send` and `full-stop` with an independent reviewer selected from available models. Both the default and `--full` leave them out.

pstack-t3 ports [Lauren Tan’s pstack](https://github.com/cursor/plugins/tree/main/pstack) to T3 Code. See [how it works](docs/how-it-works.md), [upgrade notes](docs/upgrade-1.0.md) and the [MIT license](LICENSE).

<p align="center">
  <a href="https://github.com/creedants/pstack-t3/actions/workflows/ci.yml"><img src="https://github.com/creedants/pstack-t3/actions/workflows/ci.yml/badge.svg" alt="ci"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="license: MIT"></a>
  <a href="upstream.json"><img src="https://img.shields.io/badge/upstream%20pstack-0.15.51-555.svg" alt="upstream pstack 0.15.51"></a>
  <a href="https://github.com/creedants/pstack-t3/releases"><img src="https://img.shields.io/github/v/release/creedants/pstack-t3" alt="release"></a>
</p>

<p align="center">
  <a href="docs/guide.md">Guide</a> ·
  <a href="docs/skills.md">All skills</a> ·
  <a href="docs/cli/README.md">Command-line reference</a> ·
  <a href="docs/how-it-works.md">How it works</a> ·
  <a href="docs/live-runs.md">Live runs</a>
</p>
