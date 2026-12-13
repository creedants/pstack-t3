---
name: pstack-run
description: "Use $pstack-run for local fixes, independent review or authorized programs. Keep named playbooks and project gates."
---

# Adaptive execution

Read [the pstack-t3 runtime](../pstack-runtime/SKILL.md) before spawning workers, choosing models, scheduling, or isolating work. It maps those steps onto T3's orchestrator tools.

## Choose the route

For one understood, reversible local change with no sensitive paths, work directly. For uncertainty, sensitive work, publication, coordination, recovery or requested planning, follow [planning](options.md) first.

## Direct

Batch by dependency. With the first read, capture `git rev-parse HEAD`, inspect the affected code and reproduce the smallest safe counterexample when known. Once confirmed, write the fix and regression tests together. Test both sides of the boundary and one behavior that must stay unchanged. Preserve unrelated edits. Switch to planning if scope or risk grows.

## Finish

Follow project rules and [command capacity](../pstack-runtime/isolation.md#local-command-capacity). Run required tests and build. In the same call inspect the diff and new files. For direct Git work run `python3 <this skill>/scripts/route.py --local-check <saved SHA>`. Escalate any blocker through [planning](options.md). Keep the highest review requirement. Verify [committed handoffs](handoff.md) after commits. Report evidence and risks. Never infer publication permission.
