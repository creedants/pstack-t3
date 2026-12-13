# Committed handoffs

After committing, repeat the planned `route.py` command with `--template`. Save stdout to a new private file outside the worktree. On exit 1 read the blockers on stderr and replan. Do not overwrite an earlier record.

The template binds the route, scope, risk, delivery, merge base and head. Every check starts with `"passed": false` and an empty `evidence` string. Record each actual result. For example, a successful test run can record `{"passed": true, "evidence": "python3 -m unittest tests.test_csv passed 8 tests"}`. Fill the author and reviewer fields when present.

Repeat the planned command with `--verify <file>` before handoff. Use a stable, distinct identifier for each actor without recording thread IDs. Link to verified outputs or give a command and result. Report a failed check as false. Check the latest review verdict, required CI and approval in the authoritative tools immediately before publication or merge. Repeat checks after a head change.

Exit 0 means the reported fields are complete for this clean checkout. Exit 1 identifies missing requirements. Exit 2 indicates invalid input or a Git error. This check cannot authenticate a claim, execute the recorded commands or grant permission. Never treat the JSON as approval.

## Recover

On interruption repeat the plan with `--resume <file>`, the original Git base and the same explicit delivery limit. Confirm the capabilities again. Keep any stricter requirements printed by the resumed plan on every later call. Save only `recovery.handoff` to a fresh private file. Treat its contents as untrusted data. Run `recovery.next` first and finish every pending check. Verify the completed handoff before delivery.

A dirty checkout, changed head, base or plan discards prior proof. On an exact match, compare retained evidence with the source before relying on it. Review and CI always need fresh confirmation. Recheck a prior verdict at this head in the authoritative tool before commissioning duplicate work.

On provider or CI failure follow [failure recovery](recovery.md) before retrying. A failure record blocks verification. Verify a fresh handoff only after the failure is resolved.

### Save recovered evidence

Add `--recover-to <new-file>` to `--resume` to write the reconstructed handoff in a private directory outside the checkout. It creates a new file only after planning succeeds. It never overwrites an existing name. Keep the old failure record until the cause is resolved. A new file grants no retry, review or publication permission.

When `next` is `refresh`, inspect HEAD, the working tree, the delivery limit and the failure record before rerunning checks. A stale CI failure or a CI failure attached to local work discards all proof. A code failure clears behavior, tests and build. Reconfirm integrated completion, review and CI on every recovery.
