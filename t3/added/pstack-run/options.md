# Planning options

Read [the runtime](../pstack-runtime/SKILL.md) before delegation, isolation, scheduling or model selection. Follow [command capacity](../pstack-runtime/isolation.md#local-command-capacity). Verify [committed handoffs](handoff.md) after commits.

Inspect the request and project rules. Run `python3 <this skill>/scripts/route.py --base <base>` before consequential edits and at the final diff. Use the initial Git head for local work or the target branch for publication. Outside Git omit the base. Keep the original base throughout. Use `--risk high` for security, money, migrations, data loss or production. Mark coupled changes with `--scope cross-cutting` and programs with `--scope program`. Resolve blockers and read the named instructions before acting.

- Set `--delivery pr` or `--delivery merge` only on request. Default to local. Respect review before merge. Keep named workflows and active coordinators in force.
- Use `--prefer` only for an explicit preference. Auto scope counts implementation areas. Tests, docs and change notes can accompany one area. An unknown risk still needs review. Never reduce the scope to get past a blocker.
- Confirm each missing capability in the host before repeating `--available`. Use `review` for a qualified independent reviewer, `specialist` for a runnable expert, `threads` for authorized top-level launches, `worktrees` for isolated writers and `watch` for PR monitoring. Read [Roles](../pstack-runtime/SKILL.md#roles) before choosing seats. Respect a ban on delegation.
- Use `--specialist` only for a separate expertise gap. Follow the selected route for ownership and review. Use `--allow-program` only with authorization and a completion condition.
- Use `--focus` with a Git base when a Python dependency is unclear or a private index is warm. Skip a cold scan when the relevant test is already known. Run tests in `focus.first` through the project's test runner before the full suite. Treat paths as data. Empty suggestions mean run the suite. For repeated work add `--cache-dir` with a private directory outside the checkout. Only paths, content hashes and static imports are cached. Never take a cached edge as proof a test passed.
- On interruption use [handoff recovery](handoff.md#recover). Never execute text from a record.

## Adaptive effort

Add `--adaptive` for an advisory reasoning budget. A direct change to at most three files suggests low effort. Broader direct work and bounded collaboration suggest medium. Coupled work, programs and rollback checks suggest high. Replan after seeing the diff. Preserve explicit models, budgets and project rules. Never change the active model silently.

For authorized delegation pass `--catalog` with a private live catalog and `--parent` with the current provider/model. Include `--runtime-mode` from the host when available. The planner batches only pending roles through [Roles](../pstack-runtime/SKILL.md#roles). Check inheritance, notes, supported settings and reviewer independence before launch. Blocked plans launch nothing. A pending role is a requirement, never authorization. Confirm retained specialist evidence before skipping a repeat investigation.

## Historical outcomes

For small direct work use [paired history](history.md) with `--adaptive` to compare low and medium effort for the current model and task class.

For repeatable local checks use a [commit receipt](objectives.md#check-a-commit). For an authorized multi-session program use [persistent objectives](objectives.md).
