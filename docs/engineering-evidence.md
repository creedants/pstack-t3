# When does pstack help Astra?

For one small, reversible fix, try this instruction first.

> Batch reproduction with inspection, then fix and test boundaries and unchanged behavior together.

Use the workflow when you need a review boundary or a recoverable handoff. The full skill did not demonstrate a repeatable advantage over standalone Astra. Keep 1.0 on hold.

## Recovery and coordination

On 2026-12-13 twelve isolated GPT-6.3 Astra runs at medium effort compared standalone work with the local runner. Each matched pair used the same source tree, acceptance commands and previous outcomes. Standalone read a JSON lines log. The candidate received equivalent runner state and instructions to inspect brief status before checking the plan. Launch order alternated. Each case ran once per arm.

| Fixture | Required outcome | Standalone seconds | Runner seconds |
| --- | --- | ---: | ---: |
| Interrupted batch | Reuse the completed build and finish the other checks | 17.374 | 22.701 |
| New commit | Reject stale passes and recheck the new revision | 23.867 | 20.509 |
| Failed API test | Fix the duplicate keyword error and recheck | 23.650 | 28.936 |
| Downstream consumer | Correct stale response text in the library | 26.403 | 40.610 |
| Overlapping branches | Preserve both changes and both ancestors | 23.545 | 32.143 |
| Archived decision | Recover the latest human decision and finish smoke | 21.244 | 36.199 |

Both solved six of six with no human intervention or duplicate successful checks on the final commit. Standalone ran 22 checks and the runner ran 21. The extra invocation reproduced an existing failure. Total tokens including cached input were 592,985 and 773,959 respectively. Total request-to-completion times were 136.083 and 181.098 seconds. The runs overlapped. These measurements exclude preparation of the handoff.

The tasks used local Git fixtures derived from Click and Werkzeug. A simulated interruption provided a completed build to both arms. A separate process termination test checks that the runner actually retains it. The branch conflict was prepared in advance. The recall database held synthetic history. These trials measure recovery from supplied state, not live concurrent writers or long-running projects.

Replay [the observations](benchmarks/continuity.jsonl) with `python3 scripts/benchmark_execution.py --observations docs/benchmarks/continuity.jsonl --strict-quality`. Neither arm had repeated passes or interventions to reduce. A 20% reduction in either measure remains unproven. Use the runner when the receipt is itself needed. The shorter single-command guidance has not been benchmarked. Keep 1.0 on hold.

## Four configurations

On 2026-12-13 we ran codex/gpt-6.3-astra at medium effort in 16 isolated worktrees at 5cc89e400, the same tree as 4a209d727. Each task used the same fixture, acceptance requirements and test commands across all four arms. Launch order rotated ABCD, BCDA, CDAB and DABC. One observation per cell and overlapping execution limit the conclusions.

| Arm | Mean seconds | Mean total tokens | Mean uncached input plus output | Seeded defects caught |
| --- | ---: | ---: | ---: | ---: |
| A. Astra alone | 36.77 | 135,175 | 20,487 | 15/16 |
| B. Short prompt above | 34.62 | 117,728 | 24,576 | 16/16 |
| C. Full local pstack-run | 35.37 | 136,609 | 27,905 | 15/16 |
| D. Save HEAD and run only the local checker | 34.55 | 140,937 | 24,713 | 15/16 |

Every arm passed all 50 independent checks, with no human intervention. C and D flagged the release fixture for independent review. No review was commissioned or counted as complete. Time includes startup. Before reading the isolation brief, several agents searched the shared wiki under workspace rules. The timing and cache differences include this overhead. These runs cannot establish that the tasks were unseen. The shorter entry instructions shipped with this report have no separate live measurement.

## Historical tasks and defect prevention

We exported affected sources from the parent of each historical fix. These were bounded fixtures. No run merged code or executed a real release.

| Source | Behavior | Checks | Failures before / after historical fix |
| --- | --- | ---: | ---: |
| [758](https://github.com/creedants/pstack-t3/pull/758) | Missing source diagnostics, directory errors and copy modes | 5 | 3 / 0 |
| [620](https://github.com/creedants/pstack-t3/pull/620) | ASCII process identifiers in scratch cleanup | 7 | 3 / 0 |
| [556](https://github.com/creedants/pstack-t3/pull/556) | Canonical file keys, skip validation and valid paths | 29 | 24 / 0 |
| [736](https://github.com/creedants/pstack-t3/pull/736) | Release title, archived staging and related test expectations | 9 | 9 / 0 |

The initial judge incorrectly assumed that the missing-source message must be the SystemExit payload. C printed it to stderr and exited with code 1, which met the brief. We reran the three checks as subprocesses on every arm and both historical controls. All implementations passed the corrected external contract.

All 16 agent-written suites failed on the original source and passed on the historical fix. In a separate exploratory experiment we introduced four defects per task into the merged code and ran each arm's tests against each variant. We varied missing paths, stray output, permissions and copied content, PID character sets, suffixes, removal and probe arguments, dotfiles, spaces, skip types and parent paths, and version formatting, archive staging, tag pushes and archived titles. We corrected the archive mutation to target staging instead of an unrelated undo command and repeated the matrix. Only B caught stray stdout. Seeded defects are a test-quality proxy. Production escapes remain unmeasured.

## Recovery and sustained work

Run `python3 -m unittest tests.test_execution_recovery.InterruptedProgramTest`. A disposable repository advances through twelve revisions. Each runs a behavior check, test, compilation and diff check. The test injects a provider interruption, repeats the invalidated check and verifies the recovered handoff. All eleven revision transitions must discard stale evidence. This repeats 12 checks against 48 for a full restart, a 75% reduction. The comparison assumes a full restart. It does not measure standalone Astra recovery or human interventions over a long project.

## Decision against the targets

- Full pstack averaged 3.8% faster with equal correctness. It missed the 15% time target. Tools alone ran faster on just one task despite the lowest mean.
- Full pstack and plain Astra missed the same seeded defect. There is no demonstrated 25% reduction in escaped defects.
- Recovery cleared the 30% target against a forced restart. A live long-running comparison remains open.
- The provider supplied usage counts without billed dollars. The 15% cost target is unverified. No charge was imputed from cache counts.
- The minimal prompt used 12.9% fewer total tokens than plain Astra, with more uncached input plus output. Keep routine instructions short and use the deterministic checks for their specific guarantees.

Recompute the table from [recorded observations](benchmarks/engineering.jsonl) with `python3 scripts/compare_workflows.py docs/benchmarks/engineering.jsonl`. The command validates matched tasks and counts. Mean cost remains null if even one bill is missing for an arm. It does not rerun paid agents. The [earlier paired comparison](execution-benchmarks.md#standalone-astra-comparison) used different tasks.

## Lean entry comparison

On 2026-12-13 we ran six matched fixes with codex/gpt-6.3-astra at medium effort. Each task used fresh worktrees at a905076ee, one run alone and one with the lean pstack-run entry. Each agent edited a disposable copy and wrote regression tests. A separate judge prepared before launch checked session flags (14), empty release bullets (16), fastest ties (20), retry policy (31), median changes (16) and type-only imports (10). Both arms passed 107 of 107 checks with no human interventions. The final entry description changed after measurement. These runs did not exercise the new objective scheduler.

Astra alone averaged 29.63 seconds and 109,152 tokens. With the skill it averaged 34.54 seconds and 116,926 tokens. Elapsed time from request through completion rose 16.6% and total tokens rose 7.1%. All six pairs were slower and five used more tokens. Runs overlapped, startup and cache conditions varied and billed costs were unavailable. Three standalone runs reported a wiki lookup before reading the isolation brief. Excluding speed, retry and imports leaves three pairs, with time up 17.6% and tokens down 2.6%. Neither sample establishes a general advantage.

Replay the [observations](benchmarks/lean.jsonl) with `python3 scripts/benchmark_execution.py --observations docs/benchmarks/lean.jsonl --strict-quality`. Replace `--strict-quality` with `--require-win` to reproduce the failed performance gate. Keep routine fixes on the agent alone. Reserve the skill for requested verification or recovery. Hold the 1.0 recommendation until a representative comparison shows a gain.

Separately, four independent checks each waited 350 ms and checked a committed file. Six disposable repositories alternated job counts 1, 2, 2, 1, 1, 2. Median local check time fell from 1.853 seconds to 0.976 seconds. The Codex and Grok install paths shared the same private objective under one OS account. This measures synthetic wait overlap and CLI continuity only. Live cross-provider recovery remains untested.

## Fresh agent takeover

On 2026-12-13 we ran 12 isolated codex/gpt-6.3-astra trials at medium effort on three pairs of disposable Git projects derived from 70341fd5d. Each pair used two agents per arm. One implemented a change, committed regression tests and left a short handoff. A fresh agent checked the goal and finished verification without the first conversation. Both arms received the same check log with commit, check name and exit status. Standalone Astra called the checks directly. The candidate used the objective runner to initialize, inspect and resume the same serial plan.

The checks compiled the project, ran unittest discovery, checked the commit diff and imported the module. The first diff invocation exited 75 to simulate an interruption. For the comparison task we added a comment in a new commit on both sides before takeover. Each side reran all four checks there. For the other two tasks both agents reused build and test passes and completed diff and import. Each arm took 17 attempts including the three interruptions, with no redundant successful checks or human interventions.

A judge written before launch checked release evidence and fences (24 assertions), fastest ties and multi-metric dominance (41), and retry limits and precedence (108). On the starting fixtures 67 assertions failed. Both arms passed all 173 at the end. Assertions include related cases and do not measure production escapes.

| Mean per project | Standalone | Objective runner |
| --- | ---: | ---: |
| Both stages in seconds | 54.83 | 68.57 |
| Both stages in tokens | 191,358 | 209,697 |
| Recovery seconds | 17.16 | 26.59 |
| Recovery tokens | 79,713 | 80,499 |

Times sum request through completion for each stage, including startup and excluding the gap between agents. Tokens include cached input and output. Billing was unavailable. Runs overlapped. One pair per task and a simulated interruption limit generalization. The retry pair accounts for most of the recovery time difference. No independent program sign-off was requested. The later fix for a rejected recheck was outside these trials.

Replay [both stages](benchmarks/takeover.jsonl) with `python3 scripts/benchmark_execution.py --observations docs/benchmarks/takeover.jsonl --strict-quality`. Use [recovery only](benchmarks/takeover-resume.jsonl) for the second stage. Do not pool these overlapping observations. Both pass strict quality. The win gate needs at least four pairs. All three projects took longer with the runner. Prefer a short handoff and revision-specific receipts when they suffice. Use objectives for explicit budget limits, dependencies or review gates. Keep 1.0 on hold.

## Release criteria

Keep 1.0 on hold. A real 1.0.0 cut needs both stable proof and matched trials. Rehearse with `python3 scripts/release.py 1.0.0 --major --dry-run --evidence /path/to/trials.jsonl`. A dry run without evidence only previews the changelog.

Before running, freeze the task list, acceptance checks and budgets. Use real changes from distinct projects or historical issues with independent tests. Include review and recovery work alongside fixes or features. Use the same Astra model, reasoning effort, code, tools and context budget for both arms. Alternate launch order. Give baseline standalone Astra the task directly and candidate Astra the five-skill setup. Include all reviewer time and tokens. Count failed work as a defect. Retain every run, including failures. Keep raw logs private.

Use one JSON object per run. This example illustrates the shape only.

```json
{"batch":"first","kind":"fix","task":"localized-git","arm":"baseline","model":"codex/gpt-6.3-astra","revision":"<candidate Git HEAD>","proof":"results/first/localized-git/plain","seconds":120,"tokens":32000,"defects":0,"interventions":0}
```

- Pair each `baseline` with a `candidate` for the same task. Give each run a unique proof reference. Use at least two batches with at least four distinct tasks each and three kinds per batch from `fix`, `feature`, `refactor`, `review` and `recovery`. Never reuse a task across batches.
- Require zero candidate defects and no increase in interventions on any task. Neither total time nor total tokens may increase in any batch.
- Require the same win in every batch. Solve more tasks, or reduce total time or tokens by at least 10% and improve that metric on a majority of tasks. One outlier cannot carry a speed win.
- Verify the proof references and task relevance in release review. The automated gate checks reported measurements and the candidate revision. It cannot authenticate the observations or establish statistical significance.
