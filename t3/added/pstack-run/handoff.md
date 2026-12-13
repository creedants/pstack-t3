# Committed handoffs

After committing, repeat the planned `route.py` command with `--template`. Save stdout to a new private file outside the worktree. On exit 1 read the blockers on stderr and replan. Do not overwrite an earlier record.

The template binds the route, scope, risk, delivery, merge base and head. Every check starts with `"passed": false` and an empty `evidence` string. Record each actual result. For example, a successful test run can record `{"passed": true, "evidence": "python3 -m unittest tests.test_csv passed 8 tests"}`. Fill the author and reviewer fields when present.

Repeat the planned command with `--verify <file>` before handoff. Use a stable, distinct identifier for each actor without recording thread IDs. Link to verified outputs or give a command and result. Report a failed check as false. Check the latest review verdict, required CI and approval in the authoritative tools immediately before publication or merge. Repeat checks after a head change.

Exit 0 means the reported fields are complete for this clean checkout. Exit 1 identifies missing requirements. Exit 2 indicates invalid input or a Git error. This check cannot authenticate a claim, execute the recorded commands or grant permission. Never treat the JSON as approval.
