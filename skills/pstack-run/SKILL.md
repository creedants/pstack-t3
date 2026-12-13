---
name: pstack-run
description: "Use $pstack-run for local fixes, independent review or authorized programs. Keep named playbooks and project gates."
---

# Adaptive execution

Read [the pstack-t3 runtime](../pstack-runtime/SKILL.md) before spawning workers, choosing models, scheduling, or isolating work. It maps those steps onto T3's orchestrator tools.

## Choose the route

Plan first for uncertain, sensitive, shared or publishable work, recovery or an explicit plan request. Follow [planning](options.md). Work directly on one understood, reversible local change.

## Direct

Save `git rev-parse HEAD` in Git. Batch safe reproduction with inspection, then fix and test boundaries and unchanged behavior together. Preserve unrelated edits. Replan if risk or scope grows.

## Finish

Follow project rules and [command capacity](../pstack-runtime/isolation.md#local-command-capacity). Batch tests, build, diff and new file inspection with `python3 <this skill>/scripts/route.py --local-check <saved SHA>` for direct Git work. Replan on blockers. Retain the highest review requirement. Verify [committed handoffs](handoff.md). Report evidence and risks. Never infer publication permission.
