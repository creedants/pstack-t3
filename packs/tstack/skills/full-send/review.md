# Independent review for full-send and full-stop

Keep the implementation in the current session. With GPT-6.3 Astra, use its
existing context to reproduce the issue, make the change and verify it.
Do not launch another writer or a planning panel. Respect the user's model
choice. Never claim a model switch that the harness did not make.

## Select one reviewer

1. Inspect the complete diff against the base, including new files. Record
   the head, scope and observed checks. Reuse a prior approval only when its
   base, head, working diff, reviewer and requested workflow still match,
   no findings remain and the user did not request a fresh review. Cite
   the evidence and skip delegation in that case.
2. Honor an explicit reviewer or review workflow. For an explicit Sol loop,
   follow [sol-loop](../sol-loop/SKILL.md) for the review and its budget. For an explicit council,
   use [council](../council/SKILL.md) once. Do not add another reviewer.
   For either skill, return to the shipping gate after approval. Preserve
   full-stop’s merge prohibition. For a named reviewer, use that identity
   in step 4 and skip step 3. Stop if a requested route is unavailable.
3. Otherwise use the session's T3 `orchestrator_capabilities` result, calling
   it once if needed. Choose an available review-capable model from another
   provider first, then a different model on this provider. With only Astra,
   use a fresh isolated Astra reviewer and disclose that it used the same
   model. Respect any requirement for a different model or provider.
   Outside T3, select a fresh native reviewer if available.
4. Outside T3 use the selected native reviewer. In T3 use `delegate_task` with role `review` and the selected catalog
   identity. Follow its returned wait instructions. Never guess a model ID,
   silently replace a failed reviewer or start a reviewer from a child task.
   If delegation is prohibited or unavailable, report the missing review
   and stop before declaring readiness or merging.

## Review the evidence

Give the reviewer the base, head, changed paths, intent, constraints and
check results. Ask for a read-only inspection with no edits, publishing,
delegation or watching. Request a verdict and concrete regressions with
locations and reproduction steps. Wait before changing the reviewed files.

Verify each finding against the code. Fix confirmed issues, rerun affected
checks and explain disagreements with evidence. Skip optional polish.
Use a fresh review for changed code, limited to the delta and open findings.
Stop at three rounds. An error, timeout, exhausted budget or unresolved
material finding blocks readiness and merge. Require explicit approval of
the final diff. Recheck after a rebase or CI fix before using the merge gate.

Record the actual reviewer, reviewed revision, verdict and checks in the
handoff or PR. Keep full-stop unmerged even after approval.
