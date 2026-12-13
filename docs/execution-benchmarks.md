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

The command rejects duplicate or unpaired tasks. Each metric reports the number of complete pairs and the arithmetic mean per arm over those pairs. No provider logs, prices or transcripts are collected. The process timings above cannot establish changes in task cost, token usage or defect rates.
