# Execution benchmarks

Measure command time separately from time spent solving a task. Run the same commands on the same checkout with a trusted baseline. The benchmark executes the supplied Python file. Inspect it first. Run it from a stable working tree and keep output outside the checkout.

```bash
scratch=$(mktemp -d)
git show 24e438b6b:skills/pstack-run/scripts/route.py > "$scratch/before.py"
python3 scripts/benchmark_execution.py --baseline "$scratch/before.py" --runs 21
```

The benchmark runs one warmup per case and reverses the order on each repetition. It reports the median and nearest-rank 95th percentile in milliseconds, including process startup. A difference in the planner JSON or resolved role entries stops the comparison. Role lookup uses a disposable config directory and the test catalog. No agent launches or paid calls occur.

Use `--base HEAD^` in a clean checkout to time inspection of its latest commit. Run the script by absolute path from another checkout to test a different change. Leave the scripts and generated skills together. Use the same scope and risk inputs across runs to isolate path inspection. These inputs do not classify the actual risk of the change.

## Local sample

On 2026-12-12 the maintainer checkout had local edits against commit `24e438b6b`. The unit suite was active. Compare paired medians within a row. Machine load varied between rows.

| Python | Work | Before (ms) | After (ms) |
| --- | --- | ---: | ---: |
| 3.10.22 | Plan without Git | 94.28 | 75.67 |
| 3.10.22 | Inspect against HEAD | 156.62 | 117.32 |
| 3.10.22 | Resolve three roles separately or together | 516.11 | 173.94 |
| 3.12.16 | Plan without Git | 108.24 | 89.10 |
| 3.12.16 | Inspect against HEAD | 153.22 | 119.81 |
| 3.12.16 | Resolve three roles separately or together | 580.94 | 185.72 |

A second run replayed three merged changes in clean checkouts with Python 3.12.16, one warmup and 21 paired samples each. Both planners returned identical JSON on every pair.

| Commit | Changed paths | Before (ms) | After (ms) |
| --- | ---: | ---: | ---: |
| `3e006e50e` | 3 | 283.39 | 268.92 |
| `be94c2f74` | 22 | 176.41 | 157.95 |
| `24e438b6b` | 25 | 155.86 | 138.54 |

### Runtime decision

Keep the current Python entry points. On 3.12, skipping site initialization with `-S` cut empty startup from 24.43 to 20.30 ms. The current planner with Git took 119.81 ms normally and 119.32 ms with `-S`. On 3.10 the same switch took inspection from 117.32 to 120.02 ms. Resolving three roles in one process saved hundreds of milliseconds in both samples. These measurements support batching. They do not establish the speed or packaging cost of a native port. Before adding a second runtime, profile a bottleneck that remains after batching and compare complete commands with the same output and error cases.

## Completed engineering tasks

For a live comparison, start both runs from the same revision with the same request, acceptance tests, model, permissions and delivery boundary. Use one task name per pair. Count retries and review work in each total. Keep failures and incomplete attempts in a separate record and report them alongside the completed pairs. Check regressions over the same follow-up period. Report a change in the completion rate even when paired averages improve.

Save one JSON object per completed run in a private JSONL file outside the repo. Set `arm` to `baseline` or `candidate`. Use total elapsed `seconds`, agent `launches`, confirmed `defects` including regressions, and human `interventions`. Include `tokens` only for [complete usage](token-usage.md) across the lead and children. Use actual billed `cost_usd` when known. Omit an unknown measurement or use null. A zero means a measured zero.

```bash
python3 scripts/benchmark_execution.py --observations "$scratch/completed.jsonl"
```

The command rejects duplicate or unpaired tasks. Each metric reports the number of complete pairs and the arithmetic mean per arm over those pairs. The `change_pct` field compares candidate and baseline means. It is null for missing pairs, zero baselines and unrepresentable percentages. No provider logs, prices or transcripts are collected. The process timings above cannot establish changes in task cost, token usage or defect rates.

## Ongoing measurements

The [execution benchmark workflow](../.github/workflows/execution-benchmark.yml) runs on relevant pushes to main, every Monday and on manual dispatch. Open a run summary for the commit, Python version, median and p95 timings, planned reviewer and specialist counts on fixed tasks, and entry file sizes. A change to the expected role or route fails the sample. Planned roles are distinct from actual agent launches. Compare the same Python version across several runs. The workflow compares the previous main planner against the current one on the same runner. It flags a median increase above 25% or a batched role lookup slower than separate calls. This initial tolerance is a noise allowance, not a measured service objective. It runs outside PR merge requirements. Inspect repeated runs before attributing a slowdown to a change.

Use `--max-regression-pct N` with `--baseline` for planner timings or `--observations` for matched task metrics. An increase above N percent exits 1 after printing the report. Any positive increase from zero is flagged. Missing pairs do not count as a pass or failure. See [the live comparison](roadmap-3-validation.md). Use the paired task procedure above for cost and quality.

On 2026-12-12 the generated adaptive entry file fell from 3,207 bytes to 1,446 bytes by moving advanced options off the routine path. This measures the first file alone. A Python 3.12 import scan of 999 files in the working checkout selected `tests/test_execution_benchmark.py` for a change to `scripts/benchmark_execution.py`. It took 2.96 seconds cold and 0.12 seconds on the next call. Each cache hit still reads and hashes the source. Dynamic imports, other languages and unsupported layouts may yield no suggestions. Always run the required suite.

### Native acceleration trial

A temporary Rust 1.100.1 program compiled with `rustc -O` split NUL-delimited Git status records on stdin, dropped three status bytes, deduplicated paths in a hash set and returned the count. Python 3.12 used the planner's in-process byte set comprehension. Both received the same unique paths of the form ` M src/lib/file-<n>.py`. One warmup and 31 alternating pairs checked the returned counts.

| Paths | Python median (ms) | Rust subprocess median (ms) |
| ---: | ---: | ---: |
| 25 | 0.0044 | 0.9124 |
| 1,000 | 0.1038 | 1.0612 |
| 100,000 | 24.4316 | 15.2125 |

Keep path parsing in Python. The helper lost on typical inputs. Even the largest sample saved about 9 ms before returning the actual paths needed for review. This trial measures a subprocess boundary and says nothing about rewriting the full runtime.

### Routine planning and escalation

The benchmark replays the changed paths from [the build fix](https://github.com/creedants/pstack-t3/pull/758), [the runtime split](https://github.com/creedants/pstack-t3/pull/740) and [the release script edit](https://github.com/creedants/pstack-t3/pull/736) in separate temporary repositories. It creates empty files and asks the real planner for full and brief output. These are routing tests. They do not repeat the engineering work or measure model quality. The benchmark fails if the expected route or checks change or if a collaborative plan loses detail.

On 2026-12-12 the build fix returned 199 bytes with `--brief` and 410 bytes with full output. The runtime split kept review and returned 450 bytes in both formats. The release edit kept review and rollback and returned 551 bytes in both formats. The routine instructions went from 2,235 bytes across two files to 1,510 bytes in the entry file. This excludes shared project rules and command capacity guidance.

For the saved-head case, export the earlier planner and pass the full current hash.

```sh
previous=$(mktemp)
git show 72df4c447:skills/pstack-run/scripts/route.py > "$previous"
python3 scripts/benchmark_execution.py --baseline "$previous" --base "$(git rev-parse HEAD)" --runs 21
rm "$previous"
```

On Python 3.12.16 the 21 alternating pairs measured 69.99 ms before and 67.06 ms after for median Git inspection. The p95 went from 86.58 to 77.04 ms. Without Git the median went from 41.62 to 42.71 ms. The old and new ordinary JSON decisions matched. The saved-head case now uses one Git process instead of three. These small timing differences on one machine do not establish faster task completion.

### Individual regressions

Each metric now counts `improved`, `unchanged` and `regressed` pairs. Lower values are better for these metrics. A missing value in either arm excludes the pair from that metric. With `--observations`, use `--strict-quality` to require both defect and intervention counts for every pair. An increase in either count on any task fails even when another task improves more. Use `--max-regression-pct` separately for mean changes. See the [eight live trials](roadmap-7-validation.md).

The automated replays also check the suggested effort and confirm that adaptive planning preserves the required checks and roles. Rerun process timings with a stable working tree. Adding a file between samples changes the reported path count and invalidates the comparison.

## Standalone Astra comparison

On 2026-12-13 we compared plain Astra with the direct workflow. Each task ran once per arm in separate worktrees at the same commit with codex/gpt-6.3-astra at medium effort. We alternated launch order. Each pair shared its brief apart from the workflow instruction. Both arms edited disposable Python copies, reproduced the issue, added tests and ran unittest and compileall. We fixed the independent checks before each round. Every arm passed every check without intervention.

| Revision | Independent checks per arm | Mean seconds, plain / skill | Mean tokens, plain / skill | Result |
| --- | ---: | ---: | ---: | --- |
| Initial planning, e1fbd22ac | 58 | 36.34 / 39.34 | 88,024 / 106,445 | Miss |
| Final local check, df642cd2e | 51 | 26.67 / 29.39 | 87,032 / 90,995 | Miss |
| Reproduce during inspection, 3f9aed55e | 144 | 28.49 / 28.21 | 86,239 / 72,332 | Pass |

Each row uses four different tasks. Compare arms within a row. The final round covered memory validation, fenced release evidence, effort selection and symmetric percentage changes. Total tokens fell 16.1% and elapsed time fell 1.0% on average. Only effort selection ran faster. Three tasks used fewer tokens. Timing includes startup and overlapping runs. Cached input fell from 255,360 to 195,200 tokens in aggregate. Uncached input plus output rose from 89,597 to 94,127. Billing was unavailable. The sample cannot establish lower cost, a general speed advantage or better coordination.

Replay the two new rounds below. The first returns a nonzero exit status. The second passes.

```sh
python3 scripts/benchmark_execution.py --observations docs/benchmarks/local-check.jsonl --require-win
python3 scripts/benchmark_execution.py --observations docs/benchmarks/batched-reproduction.jsonl --require-win
```

Use `--require-win` with at least four complete pairs. Count a task as solved when it has zero failed independent checks. Reject any per-task increase in defects or interventions. Require more solved tasks or at least 10% lower mean seconds or total tokens with no increase in the other metric. Keep the raw observations and report failed rounds as well as wins.

See the [four-way historical comparison](engineering-evidence.md) for the short prompt, tool-only run and recovery replay.
