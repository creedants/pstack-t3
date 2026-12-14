---
name: pstack-run
description: "On request, verify a change or resume a handoff."
---

Use this file’s real path.

## Direct

Skip routing for routine work. For a requested check save `git rev-parse HEAD` before edits. [Plan](options.md) for coordination. [Resume](handoff.md#recover) with current proof.

## Finish

Keep user, project, review and [capacity](../pstack-runtime/isolation.md#local-command-capacity) limits. Check tests, build, diff and new files. For a requested Git check run `python3 <this skill>/scripts/route.py --local-check <saved SHA>`. Report proof and gaps. Publish only if authorized.
