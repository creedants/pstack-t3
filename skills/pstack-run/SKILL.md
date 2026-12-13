---
name: pstack-run
description: "Use when the user invokes $pstack-run for adaptive engineering work. Handle bounded local changes directly, bring in independent review for consequential work and coordinate authorized programs. Preserve explicitly named playbooks."
---

# Adaptive execution

Read [the pstack-t3 runtime](../pstack-runtime/SKILL.md) before spawning workers, choosing models, scheduling, or isolating work. It maps those steps onto T3's orchestrator tools.

Use this entry point for a new task. Keep an existing coordinator, named playbook, project gate or stricter user constraint in force. Never use this skill to drop a requirement from active work.

## Choose the route

1. Read the project instructions, inspect the affected surface and name the observable result. For Git work record the starting commit with `git rev-parse HEAD`. For publication use the actual target branch as the base. Keep the same base through the task.
2. Run `python3 <this skill>/scripts/route.py --scope bounded --risk routine --base <base>` with the facts below. Use the absolute skill path. Outside Git omit the base for local work. The command plans only.
3. Read only the file named by `instructions` on a planned result. Replan when scope, risk, capabilities or delivery change and after inspecting the final diff. Preserve the highest review requirement discovered during the run. A blocked result lists what is missing. Resolve it from available tools or report the exact constraint. Never downgrade a review to get past a blocker.

| Input | How to decide |
| --- | --- |
| `--scope` | Use `bounded` for one outcome in one area, `cross-cutting` for coupled areas and `program` for multiple sustained units with a completion condition. |
| `--risk` | Use `routine` only for understood, reversible work. Keep `unknown` until investigated. Use `high` for trust boundaries, data loss, migrations, production, money or irreversible effects. Path matches can raise the review requirement. |
| `--delivery` | Default to `local`. Use `pr` or `merge` only at the user's request. Review before merge stays a hard stop. |
| `--prefer` | Leave at `auto` unless the user names a route. Use `--specialist` for a distinct expertise gap and `--allow-program` only for authorized autonomous coordination. |

Start without capability flags. For missing capabilities, confirm the host permits each action and the tools work. Read [the runtime](../pstack-runtime/SKILL.md#roles) before choosing seats. Repeat `--available` for each confirmed capability. Use `review` for a separate qualified reviewer, `specialist` for a runnable requested expert, `threads` for authorized top-level launches, `worktrees` for isolated writers and `watch` for PR monitoring. Respect a ban on delegation. Never infer capability from a model name.

## Finish

Run every check in `checks`. Show the behavior before and after, the test and build results, the reviewed diff and remaining risks. Follow project checks and [command capacity](../pstack-runtime/isolation.md#local-command-capacity). For committed handoffs use [the evidence check](handoff.md). Report any missing proof. Never commit, push or merge merely to satisfy the planner.
