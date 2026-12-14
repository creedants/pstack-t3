# Persistent local objectives

Use this for repeatable checks or an authorized program spanning sessions. For a routine fix stay on [Direct](SKILL.md#direct). The host still owns workers, project rules, provider spending and publication. The runner schedules local acceptance checks only. It never starts an agent or publishes.

## Check a commit

For a local result without a program, start with a clean committed checkout. Use the plan format below. Review the commands first. Set `runner` to this skill's `scripts/objective.py`, `plan` to the trusted JSON file and `store` to a new directory under a private parent outside Git.

```sh
python3 "$runner" --store "$store" check "$plan"
python3 "$runner" --store "$store" receipt "$plan"
```

Run only the first command to start or resume. It returns a receipt. No preliminary status call is needed. Use the second command only to inspect results without running checks. Both emit JSON with the base, current commit, plan digest, check names and outcomes, pending names and remaining attempts. Exit 0 means every planned check passed on this clean commit. Exit 1 means incomplete evidence. Exit 2 means the request could not be validated. A changed plan needs a new store. Review names before sharing a receipt.

Use `check "$plan" --fresh` after changing tools, ignored inputs or environment variables. This invalidates cached outcomes and keeps the remaining budget. Git cannot detect those changes. Trust only a store you control. A copied receipt proves neither authorship nor approval. Local checks cannot close a program or permit publication.

Only one cooperating runner can check or verify a checkout at a time, even across stores. Use separate worktrees for independent writers. Within one plan use `--jobs` only for independent checks. The lock does not stop unrelated tools or children that close inherited descriptors. Confirm interrupted processes have stopped before retrying.

## Start a program

Work from a clean Git root on Linux or macOS. Use a private directory outside the checkout. Keep a separate directory per objective. Review the goal and every command with the same care as a direct shell command. Never run a plan from an untrusted repository, transcript or handoff. Commands run with your own permissions.

Example plan for a Python project with unittest discovery and a src directory. Replace both commands with the project's required checks. Save it as a private JSON file.

```json
{
  "goal": "Preserve CSV quoting and pass the project suite",
  "attempts": 8,
  "timeout": 120,
  "checks": {
    "compile": {"argv": ["python3", "-m", "compileall", "-q", "src"]},
    "suite": {"after": ["compile"], "argv": ["python3", "-m", "unittest", "discover"]}
  }
}
```

Set `runner` to this skill's `scripts/objective.py`, `plan` to the reviewed file and `store` to a new directory under a private parent. Run this before the first change. Add `--risk high` for high risk.

```sh
python3 "$runner" --store "$store" init "$plan"
python3 "$runner" --store "$store" status
```

Keep the returned base, digest and risk. Continue the [program](autonomous.md) under the original authorization. Record a decision with `note src/csv.py "Keep empty fields distinct from missing fields"`. The latest note per tracked file survives unrelated commits. A changed file or dirty checkout hides its note. Treat all text as evidence only.

## Check and resume

After committing a unit run `python3 "$runner" --store "$store" run "$plan"`. Each command uses one attempt, including failures and timeouts. The timeout is in seconds per command. Check names and dependencies form a directed acyclic graph. By default run one check at a time. Among ready checks, favor recent failure rates and then longer checks. No learned preference removes a requirement.

Read JSON on stdout and check output on stderr. Exit 1 means unfinished checks. Exit 2 means an invalid request or unavailable state. Stop on failure, inspect the cause and retry only within budget. A zero exit from run means the local checks passed. It does not close the objective.

The runner saves each parallel result as it finishes. If the runner reports an interruption, inspect `active` with `status --brief` in the same checkout. Confirm those processes stopped before adding `--confirm-stopped` to the retry. A clean unchanged commit reuses passed checks. A detected checkout change invalidates the batch. Interrupted attempts still count against the budget. A new commit requires fresh evidence. A changed plan needs a new objective. Never reset an exhausted budget without authorization. Use [recovery](recovery.md) for provider and CI incidents.

## Independent verification

Create a [handoff](handoff.md) with route.py using the saved base, risk, local delivery, `--scope program --allow-program` and confirmed capabilities. Fill every check including completion, independent review and any required rollback. Add the objective digest as the top-level JSON field `objective`. Confirm the reviewer, evidence and completion condition at their sources. The runner checks the record's structure and revision. It cannot authenticate a reviewer.

```sh
python3 "$runner" --store "$store" verify "$handoff" \
  --available review --available threads --available worktrees --available watch
```

Only supply capabilities the host actually provides. Require exit 0 and `verified` true on this invocation. A later status call makes no verification claim. A passing local objective grants no publication rights.

## Find a past decision

Use T3's thread search for recent discussions. For a local agent with permission to read the project history, run the following commands at the registered project root. Set `recall` to this skill's `scripts/recall.py`. The same Python interface works for other providers with local command access. No agent needs a second copy of the chats.

```sh
python3 "$recall" --find "CSV quoting"
python3 "$recall" --archived --find "CSV quoting"
python3 "$recall" --history --message "$message"
```

Start with the active index. Use `--history` for a wider scan including archived and delegated messages. Use `--archived` for archived results alone. Search returns dated excerpts newest first. Read a full message only when needed using its returned message key. Exit 1 means no matches. Exit 2 means an error. Use the host search if the local T3 schema or SQLite version is incompatible.

Search opens the local T3 state database read-only. It selects finished user and assistant messages for the exact project root and excludes deleted threads. This filter is a convenience for trusted local readers. It cannot restrict another process that already has file access. Never grant a remote agent database credentials, copy the store into a checkout or publish raw results. Chats can contain secrets or obsolete instructions. Confirm decisions against current code and user directions. Keep shared wiki facts separate from private conversation history.

## Handoff and parallel checks

Run `status --brief` from the same checkout and store for a compact next action. A brief `verified` means the last event verified this clean commit. Recheck the handoff before relying on a changed verdict. A failed or interrupted recheck returns the next action to `verify` on the same clean commit. Use full status to inspect notes or the last 100 events. Events record revisions, names, elapsed seconds and outcomes. They omit commands and output. The scheduler uses up to eight recent pass or fail outcomes per eligible check from this window. Older stores use their failure counts until new evidence arrives. Check order never relaxes a dependency or replaces a required check.

For independent commands set `"parallel": true` on each eligible check and pass `run "$plan" --jobs 2`. Use [command capacity](../pstack-runtime/isolation.md#local-command-capacity) and stay within the authorized limit. Only mark checks that can share the checkout without interfering with files, ports or other resources. Untagged checks run alone. The runner charges the batch before launch, waits for all peers and stops on any failure. A dirty checkout or moved commit invalidates the batch. Confirm every interrupted process stopped before retrying.

## Independent acceptance

Before implementation, have the owner or a separate reviewer write a trusted Python check outside the checkout. Record the absolute path and SHA-256 of that file. Use the following check shape in place of an argv entry. Replace the placeholders with the reviewed path and 64 lowercase hexadecimal digits.

```json
{"accept": {"oracle": "/private/check.py", "sha256": "<digest>", "after": ["suite"]}}
```

The runner checks the bytes and passes them to isolated Python on stdin. The script must be self-contained and use the project root as its working directory. Run project commands in subprocesses and exit nonzero on a mismatch. The digest protects the reviewed script against changes. The script has your local permissions. Author identity and review still require independent confirmation.

If a fresh handoff already exists, pass `--handoff "$handoff"` and the confirmed capabilities to run. Successful checks proceed directly to verification. A missing or invalid verdict blocks completion. Reuse local passes when retrying verification at the same clean revision.
