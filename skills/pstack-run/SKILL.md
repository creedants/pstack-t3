---
name: pstack-run
description: "Use $pstack-run for adaptive engineering work. Pick direct work, independent review or an authorized program. Keep named playbooks and project gates."
---

# Adaptive execution

Read [the pstack-t3 runtime](../pstack-runtime/SKILL.md) before spawning workers, choosing models, scheduling, or isolating work. It maps those steps onto T3's orchestrator tools.

## Choose the route

1. Inspect the request and project rules. Record `git rev-parse HEAD` before edits. For publication use the target branch as base. Keep that base throughout.
2. Run `python3 <this skill>/scripts/route.py --base <base>`. Outside Git omit the base. Add `--risk routine` only for understood reversible work. Use `--risk high` for security, data loss, migrations, money or production. Declare coupled work with `--scope cross-cutting` and programs with `--scope program`.
3. For Python test selection with `--focus`, publication, missing capabilities, delegation or recovery read [options](options.md). Resolve blockers before acting. Read only the planned `instructions` file. Replan on changed facts and at the final diff. Keep the highest review requirement and every user limit.

## Finish

Run every listed check under [command capacity](../pstack-runtime/isolation.md#local-command-capacity). Show before and after, tests, build, diff and risks. Check [committed handoffs](handoff.md). A plan never grants permission to publish.
