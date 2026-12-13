# Failure recovery

Read [handoff recovery](handoff.md#recover) first. Never launch a replacement while the original may still be active. Preserve the existing delivery limit.

## Provider

Record the actual failure on the private handoff. For example, add `"providerFailure": {"head": "<full SHA>", "check": "tests", "cause": "interrupted", "attempt": 1}`. Record the actual attempt number. Only the first attempt can suggest checking backups. Use `usage-limit` only for a confirmed provider limit. Use `unknown` when unsure.

Run `--resume`. The interrupted check loses its pass. A stale or unrecognized check discards all proof. Follow `recovery.providerAction` with [child recovery](../pstack-runtime/failures.md#child-recovery).

- `refresh` means inspect the current revision and replan.
- `confirm-stopped-before-retry` means check the authoritative task state and recover a completed result first. Retry a failed required slice once within the existing authorization.
- `check-configured-backups` means use [usage limits](../pstack-runtime/failures.md#usage-limit). Respect user model choices, permissions and exclusions.
- `investigate` means report the blocker and evidence. Avoid a retry loop.

## CI

On failed CI read the failed job logs and check the live PR head first. For a PR or merge, add `"ciFailure": {"head": "<full SHA>", "cause": "infrastructure", "attempt": 1}` to the private record with the actual head, cause and run attempt. Use `code` for a reproducible failure and `unknown` when unsure. Run `--resume`. Confirm `recovery.ciAction` against the live head, logs, permissions and attempt count. Stop if the head changed. For a confirmed infrastructure outage that has cleared, rerun only the failed job once if authorized. Check its run history before retrying. On a second failure or an unclear cause, report the failing job and evidence. For a code failure reproduce it locally, add a regression test, fix it and repeat the checks at the new head. Keep approval and review gates. Follow [PR monitoring](../pstack-runtime/watching.md) for waits.
