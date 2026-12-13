# Adaptive execution validation

On 2026-12-12, four isolated runs started at `2b95ace8f`. Each changed a copy of the paired benchmark reporter from `bc801c604` to calculate percentage changes from matched means, preserve validation and handle zero or missing baselines. Each wrote and ran regression tests. None edited tracked files or published a change.

The baseline used the planner from `24e438b6b` with explicit bounded scope. The candidate used automatic scope and added `--focus` at the end. Both used routine risk, local delivery and the same acceptance criteria. All four chose direct work. The baseline also exported its planner into the fixture. This is a comparison of two planner versions on one task, not a comparison with every named playbook.

| Model | Arm | Elapsed seconds | Input | Output | Total tokens | Tests written and passed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Codex GPT-6.3 Astra | Baseline | 31.796 | 89,042 | 977 | 90,019 | 4 |
| Codex GPT-6.3 Astra | Adaptive | 40.507 | 111,628 | 1,093 | 112,721 | 3 |
| Claude Opus 5.5 | Baseline | 33.148 | 231,822 | 3,287 | 235,109 | 7 |
| Claude Opus 5.5 | Adaptive | 33.653 | 169,547 | 2,803 | 172,350 | 8 |

Elapsed time runs from the T3 request to completion, including startup. T3 reported complete turn usage and no child agents. Input includes cached tokens. Compare arms within each provider. The four runs overlapped, caches differed and each cell has one observation. No human intervention was needed after launch. The provider records supplied no billed cost. A missing price is not zero.

Independent acceptance checks verified matched means, missing and zero baselines, duplicate and incomplete pairs, and invalid boolean measurements. All four passed. A separate robustness probe divided by a tiny positive duration. Both Astra versions produced infinity. Both Opus versions returned null. The shipped reporter returns null for nonfinite percentages. The probe does not measure long-term defect rates.

## Decision

Keep adaptive execution opt-in. Automatic scope remains the default inside `$pstack-run`. Neither provider completed this task faster with a cold focused scan. Astra used 25.2% more tokens and Opus used 26.7% fewer. Skip a cold scan when the right test is already known. For repeat work see [execution benchmarks](execution-benchmarks.md). Before broadening the default, repeat across different tasks, reverse the order, separate cold and warm caches and count unsuccessful attempts.

The installer reported 66/66 on Claude, Codex, Grok and Cursor. A second dry run planned zero links. A separate check resolved four provider and model pairs from the live catalog in isolated configuration. Astra and Opus ran the tasks above. Cursor with Grok 4.7 and Antigravity with Gemini 4 Neon passed resolution only. No provider catalog was stored in the repository.
