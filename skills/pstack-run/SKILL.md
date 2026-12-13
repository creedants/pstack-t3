---
name: pstack-run
description: "Use $pstack-run for adaptive engineering work. Pick direct work, independent review or an authorized program. Keep named playbooks and project gates."
---

# Adaptive execution

Read [the pstack-t3 runtime](../pstack-runtime/SKILL.md) before spawning workers, choosing models, scheduling, or isolating work. It maps those steps onto T3's orchestrator tools.

## Choose the route

Inspect the request and project rules. Before edits run `python3 <this skill>/scripts/route.py --brief --base HEAD`. Keep the returned `head` or `changes.head` as the base. Omit it outside Git. For publication start with the target branch.

Set `--risk routine` only for understood reversible work. Use `--risk high` for security, data loss, migrations, money or production. Declare coupled work with `--scope cross-cutting` and programs with `--scope program`.

For effort, history, delegation, publication, blockers, recovery or focused tests read [options](options.md). Resolve blockers first. For collaboration or a program read the named instructions.

## Direct

Work alone. Read callers and tests. Reproduce or define the acceptance example. Fix it, add regression coverage and repeat the example. Preserve unrelated edits.

## Finish

Replan on changed facts and the final diff against the saved base. Keep the highest review requirement and all user limits. Inspect staged, unstaged and new files. Run every check under [command capacity](../pstack-runtime/isolation.md#local-command-capacity). Report before and after, tests, build, diff and risks. Verify [committed handoffs](handoff.md). Plans grant no publication rights.
