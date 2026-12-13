# Collaborative

Keep one implementation owner. The lead reproduces the issue and implements the change. When a specialist is required, give that expert one bounded question and request evidence tied to the affected paths. Reuse the answer across the task. Do not request duplicate investigations.

Read [delegation](../pstack-runtime/delegation.md) before any child. Use [isolation](../pstack-runtime/isolation.md#isolation) for writers. Follow the project's worker and role requirements. If another workflow owns the code, leave it with that owner.

Run the acceptance example, project tests and build. Inspect all changes against the base. For high risk or sensitive paths, demonstrate rollback on a disposable fixture or report why the work remains blocked. Send the actual diff and reproduction to a fresh, independent reviewer per [gate review](../pstack-runtime/SKILL.md#gate-review). For local uncommitted work have the reviewer read the working tree and repeat review after any edit. Never reuse that verdict for a commit.

Replan at the final diff. Follow [opening a PR](../poteto-mode/playbooks/opening-a-pr.md) only for authorized publication and [shipping](../poteto-mode/playbooks/shipping.md) only for authorized merge. Check the [handoff](handoff.md) at the current head. Keep every project approval and queue check.
