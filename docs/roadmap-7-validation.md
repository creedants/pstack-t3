# Adaptive effort trials

On 2026-12-13 eight isolated runs used identical copies of the task inputs on the Roadmap 5 planner. The baseline used medium reasoning effort and `--brief`. The candidate used low effort and `--brief --adaptive`. Each ran the planner before and after the edit with a fixed Git base and routine risk. The host set effort when launching the trial. The planner only recommended it. All runs stayed direct. No child launched further agents.

## Tasks

- Metrics. Extend a copy of `scripts/benchmark_execution.py` to count improved, unchanged and regressed values per metric over complete pairs. Preserve validation and existing calculations.
- Sections. Fix a copy of `scripts/release_notes.py` so fenced examples supply neither headings nor content to the section check. Handle indentation, both markers, opener languages, longer closers and unterminated blocks.

All eight runs reproduced failures and passed their own regression tests. Independent checks also passed for all eight copies. Metrics checks covered ties, both directions, missing observations, validation and paired means. Section checks covered both fence characters, fake headings, missing content, mismatched and shorter closers, real text after longer closers and unclosed blocks. These were isolated tasks. The release validator in this checkout was unchanged.

## Measurements

| Model and task | Medium seconds | Low seconds | Medium tokens | Low tokens |
| --- | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra metrics | 32.354 | 29.720 | 93,895 | 88,016 |
| GPT-6.3 Astra sections | 37.280 | 30.140 | 87,353 | 86,782 |
| Claude Opus 5.5 metrics | 25.852 | 23.901 | 173,662 | 206,111 |
| Claude Opus 5.5 sections | 35.071 | 30.903 | 170,254 | 168,848 |

Time spans request through completion, including startup. Tokens include cached input and output from complete T3 turn records. No billing figures were available. Null cost means unknown. Defects count failures detected by the shared checks. Interventions count outside help after launch.

Mean elapsed time decreased 12.2% across the four pairs. Tokens fell in three pairs but increased 4.7% in aggregate. The Opus metrics run accounted for the increase. Each cell has one observation. Runs overlapped and cache histories varied. Launch order was reversed across tasks for each model. These measurements do not isolate the effects of effort, planning and cache reuse. They do not establish a general speedup, cost reduction or equal long-term quality. Keep effort recommendations opt-in.

## Reproduce the comparison

```sh
python3 scripts/benchmark_execution.py --observations docs/roadmap-7-observations.jsonl --strict-quality
```

This recomputes the report from [recorded observations](roadmap-7-observations.jsonl). It never launches agents. For new trials use the [paired protocol](execution-benchmarks.md) and record each task and model as one pair. Count incomplete attempts separately from missing measurements.
