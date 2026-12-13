---
name: pstack-run
description: "Use $pstack-run for adaptive engineering work. Pick direct work, independent review or an authorized program. Keep named playbooks and project gates."
---

# Adaptive execution

Read [the pstack-t3 runtime](../pstack-runtime/SKILL.md) before spawning workers, choosing models, scheduling, or isolating work. It maps those steps onto T3's orchestrator tools.

## Choose the route

Inspect the request and project rules. Run `python3 <this skill>/scripts/route.py --brief --base HEAD` before edits. Save `head` or `changes.head` as the base for later calls. Outside Git omit the base. For publication use the target branch from the start.

Set `--risk routine` only for understood reversible work. Use `--risk high` for security, data loss, migrations, money or production. Declare coupled work with `--scope cross-cutting` and programs with `--scope program`.

For adaptive effort (`--adaptive`), publication, delegation, blockers, recovery or focused tests read [options](options.md). Resolve blockers first. For other routes read the named instructions. For direct work stay here.

## Direct

Work alone. Read callers and tests. Reproduce or define the acceptance example. Fix it, add regression coverage and repeat the example. Preserve unrelated edits. Inspect staged, unstaged and new files.

## Finish

Replan on changed facts and at the final diff against the saved base. Keep the highest review requirement and every user limit. Run all checks under [command capacity](../pstack-runtime/isolation.md#local-command-capacity). Report before and after, tests, build, diff and risks. Verify [committed handoffs](handoff.md) only after committing. Plans grant no permission to publish.
