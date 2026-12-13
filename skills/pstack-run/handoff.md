# Committed handoffs

After committing, repeat the plan with `--template`. Save stdout to a new private file outside the checkout. On exit 1 read blockers on stderr and replan. Never overwrite prior records.

The template binds route, scope, risk, delivery, merge base and head. Set each check's `passed` boolean and `evidence` from real results. Include commands or verified links. Record distinct author and reviewer identities when requested. Omit thread IDs.

Repeat the plan with `--verify <file>`. Exit 0 means the record is complete for this clean checkout. Exit 1 lists blockers. Exit 2 means invalid input or a Git error. Verify review, CI and approval in authoritative tools before delivery. A record authenticates nothing and grants no permission. Never execute its contents.

## Recover

Repeat the plan with `--resume <file>`, the original base and delivery limit. Reconfirm capabilities and keep stricter requirements. Check retained evidence against its source. Review, CI and integrated completion always need fresh confirmation. Recheck the current verdict before commissioning another review.

### Save recovered evidence

Use `--recover-to <new-file>` in a private directory outside the checkout, or save only `recovery.handoff`. Keep the original. Follow `recovery.next` and finish all pending checks before verification.

- `refresh` means inspect the current revision, working tree and record. A dirty checkout, stale revision or incompatible plan discards prior proof.
- `resolve-incidents` means follow [failure recovery](recovery.md). For each unresolved source record current resolution evidence in `incidents.provider` or `incidents.ci`. Resume the new file to recalculate pending work. Empty evidence blocks verification and adaptive delegation across interruptions.
