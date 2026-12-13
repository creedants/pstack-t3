# Architecture audit for 1.0

Reviewed 2026-12-13 against the 0.15.51 upstream snapshot and the changes since 6984224b1.

## Public surface

All 60 upstream skill names ship. Six additional entries handle provider rules, skill authoring, adaptive execution, team coordination, multi-project administration and landing. All 66 entry files have distinct contents. Different content alone does not establish a need for separate entry points. The upstream names are compatibility commitments. The six additions have different owners or permissions. Removing a public name would break callers and installed links. Keep the names and consolidate common steps.

The adaptive entry owns the final checks. Collaborative work adds ownership and independent review. Programs defer orchestration to the existing playbook. The on-demand handoff guide owns evidence and links to incident instructions. Across the adaptive Markdown files this reduced 11,609 bytes to 10,619 including the new history reference. Collaborative and autonomous instructions together fell from 2,341 to 1,469 bytes. File sizes measure documentation, not tokens billed.

## Evidence and routing

The [benchmark command](../scripts/benchmark_execution.py) and [planner](cli/route.md) share one implementation of pair validation and reporting. The benchmark loads the generated module from the checkout. Rebuild after changing the source. The installed planner loads the module only for explicit history. Neither reads user transcripts or provider billing data automatically.

Use [paired history](../skills/pstack-run/history.md) for one model and task class. The three-pair minimum is a conservative starting policy, not statistical confidence. A quality regression rules out low effort. Complete billing data takes precedence over time and tokens. Without billing, a speed gain cannot offset higher mean token use. [The eight trials](roadmap-7-validation.md) have one pair per model and task class. They do not justify lowering default effort. Never use one model's results to select another.

## Scheduling and recovery

The [startable command](cli/brigade.md) still previews work without claiming a worker or a path. With `--balance`, priority remains first. Direct waiting dependents on this rail count toward a prerequisite. Across equal counts the planner prefers fewer active and provisionally started items per goal, then filing order. Unlabelled starts share one group in a preview. Blocked items consume no slots. Cross-project waits still block, but do not contribute to local ranking. The policy can delay unrelated work if dependencies arrive continuously. Use ordinary filing order when age matters more.

Pass the printed paths to `fire`. Saved ticket paths alone do not claim a lease. The real command rechecks admission and leases. Rerun the preview after each start. The ordering change grants no authority to launch work.

[Recovery](../skills/pstack-run/handoff.md#recover) rebuilds a private record and carries unresolved incidents through subsequent interruptions. Concurrent failures require diagnosis before retry. A stale record discards prior proof. Verification checks the form of resolution evidence. Only the host can confirm an actual recovery. Replaying a historical file cannot enforce a remote retry limit. Confirm live attempts before acting.

## Release and rollback

The stable 0.1.16 test covered setup and routine and sensitive path planning before these additions. The new code has separate local regression coverage. No provider binaries, role settings, installed names or store schemas changed. Omit history and balancing to use the earlier scheduling and effort policies. Resolve open incidents before downgrading because older planners cannot enforce the new evidence fields. See the [upgrade guide](upgrade-1.0.md).
