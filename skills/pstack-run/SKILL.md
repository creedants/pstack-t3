---
name: pstack-run
description: "On request, verify a change or resume a handoff."
---

Use this file’s real path.

## Direct

For one low-risk reversible local fix save `git rev-parse HEAD`, reproduce, fix and test. [Plan](options.md) first for wider work or blockers. [Resume](handoff.md#recover) with current evidence only.

## Finish

Keep user, project, review and [capacity](../pstack-runtime/isolation.md#local-command-capacity) limits. Check tests, build, diff and new files. For direct Git run `python3 <this skill>/scripts/route.py --local-check <saved SHA>`. Report proof and gaps. Publish only if authorized.
