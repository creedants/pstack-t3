# Changelog

## 0.11.0 (2026-12-19)

### New

- Install and verify in one command with `python3 scripts/install.py --verify`. After a provider failure, `route.py --resume` discards the interrupted check’s pass. Confirm the original process has stopped before retrying. Compare matched benchmark runs for regressions.
- Use `route.py --brief` for shorter direct plans. Git inspection reads the current head and local changes together. Installer verification now flags retired links to this checkout.
- Ask `route.py --adaptive` for effort and pending roles. Save recovered evidence with `--recover-to`. Compare per-task outcomes and reject individual quality regressions with `benchmark_execution.py --strict-quality`.
- Use paired outcomes for optional model-specific effort guidance, keep unresolved incidents across handoffs and balance waiting work with `startable --balance`. Shorter adaptive instructions preserve all public skills.
- Verify routine local work with `route.py --local-check` against the saved starting commit. Check both tracked layers and stop on unresolved conflicts or a wider review requirement.
- Use `benchmark_execution.py --require-win` with at least four complete pairs. Reject any increase in defects or interventions on an individual task. Require more solved tasks or at least a 10% reduction in time or tokens without increasing the other.
- Resume local program checks with `objective.py`. Keep an attempt budget, remember decisions by file and verify independent handoffs against the current commit.
- Search active or archived project conversations with `recall.py` from the registered T3 project root. The command reads local data only.
- Load coordination guidance on demand. Inspect progress with `objective.py --store STORE status --brief`, prioritize recent failures and run explicitly independent checks together with `--jobs`.
- Pin a trusted external acceptance script by SHA-256 and pass reviewed handoff evidence to `run` for verification after checks pass.
- Fresh installs link `$sharpen`, `$how`, `$pstack-run`, `$blast-radius` and `$recall`. Updates retain installed extras. Repeat `python3 scripts/install.py --full --verify` to include newly added skills.
- Run `objective.py --store STORE check PLAN` for a receipt tied to a clean commit. Use `objective.py --store STORE receipt PLAN` to read it without running checks. Cooperating runners now exclude overlapping checks in the same checkout.
- Install Theo Browne’s ten optional PR skills separately with `python3 scripts/install.py --tstack --verify`. Neither the default install nor `--full` includes them. Check or remove them with `doctor --tstack` or `uninstall --tstack`.
- The adapted `full-send` and `full-stop` keep the current model and require independent approval of the final diff. They can reuse a matching approval. A changed diff needs fresh review. Use `--tstack-upstream` for the original workflows.
- Add individual extras with `--skill NAME`. A real 1.0.0 release requires a consistent gain over standalone Astra across at least two independent matched batches. The comparisons so far have not established that gain.

### Fixed

- Clear the previous verification verdict when a handoff recheck starts. An interrupted or rejected recheck no longer leaves `status --brief` reporting success.
- After an interruption, inspect `objective.py --store STORE status --brief` and confirm active processes have stopped before retrying with `--confirm-stopped`. The same clean commit and plan can reuse saved passes. Interrupted attempts count against the budget.
- Run git with `LC_ALL=C` where Brigade classifies a missing repository or remote, so a non-English Git installation still classifies both. Tests drive the CLI under a French locale through a `git` wrapper on `PATH`.
- Refresh Theo Browne’s optional tstack skills and keep independent review in both Astra shipping workflows now that upstream full-stop runs separately. The adapted full-stop still stops when it cannot prevent automatic merging, and the adapted sol-loop still leaves scoped files untouched while review runs.

### Changed

- Run the table and sensitive-file checks before replacing generated skills. Add waiver header and duplicate checks, compare vocabulary text against expected rows, and scan Git-tracked paths. The four test modules share fixture helpers.
- Compare each playbook's effective `fix` and `bounce` waiver values with `docs/light-mode/rules.md`, treating a missing attempt key as no waivers, and name the expected row, or a row template for a playbook the table does not list, in every fix-and-bounce, duplicate, and unknown-attempt finding.
- Compare registered vocabulary rows in `t3/added/pstack-runtime/vocabulary.md` cell by cell, including extra cells. Name unregistered live patterns and aliases with a row template. Name stale pattern entries and alias slots with a row or a row template.
- Treat a checkout with `scripts/build.py` and `t3/scripts/roles.py` as a source checkout, so a deleted table fails even when the generated witnesses are gone.
- Detect a catalog only when one JSON object holds both `parentThreadId` and `providers`, and report the line of that object's `providers` key including a line break before its colon.
- Run the build regression test in a temporary checkout with the default build and assert the generated tree is unchanged after the refusal.
- Move the tracked-file scan into `scripts/_check/sensitive.py`, and drop the exemption entry for `scripts/_check/tables.py` now that it holds no secret-shaped text.
- Check both documentation tables with one shared parser that reports header drift, duplicate rows, and missing rows by line, plus unexpected rows in the waiver table, naming the expected header in a header finding and the expected row or the row template in each missing, duplicate, or mismatched row finding.
- Derive waiver rows from `LIGHT_WAIVERS`, counting a missing `bounce` entry as no waivers, and report unknown attempts and `fix`/`bounce` splits at the header line.
- Report unregistered forbidden patterns and retired aliases, stale forbidden patterns and alias slots, and live replacements that differ from the alias registry. Include a row or row template. When a live replacement differs from the registry, name the new replacement.
- Count catalog lines with the same line breaks the scan enumerates, so a CR-only file and a U+2028 inside a string still report the `providers` line.
- Copy only Git-tracked paths into the build regression checkout, recreating a tracked symlink with its target unread.
- Run the waiver, vocabulary, and sensitive checks once in both the standalone check and the build gate before generated skills are replaced.
- Render the thread configuration clause from its live replacement. Report drift when a paired change to the tool and registry points that alias at the thread transfer action and the document still names configuration.
- Report a waiver table inside a four-backtick block opened after a blank line as missing, even with a three-backtick line before the header. Flag a separator whose cell count differs from the header, and report a duplicate waiver row without outer pipes even when it carries an extra cell.
- Refuse a tracked path whose ancestor directory under the source is a symlink before reading it, so external file bytes never enter the build regression checkout.
- Render the thread configuration clause from its live replacement. Report a paired change to the existing thread transfer replacement when the vocabulary is unchanged.
- Track the opening fence's marker and length. Keep a three-backtick line inside a four-backtick block opened after a blank line. Collect pipe-separated body rows with optional outer pipes before comparing cell counts, so a duplicate waiver row with an extra cell is reported.
- Remove the registry comment and the fence docstring that restated the code.
- Start each table test module with the isolation prelude, so the guard installs before its other imports.
- Compare the waiver table in `docs/light-mode/rules.md` with the `LIGHT_WAIVERS` data for the documented playbooks. The standalone checker and build run the table check.
- Add vocabulary rows for the branch, rule file, plugin, speed, queue, and thread mechanisms.
- Extend `python3 scripts/check.py` to report thread IDs, catalog snapshots, and credential-shaped values by file and line.
- Test both tables and the sensitive-file checks. Sensitive-file fixtures use synthetic values.
- Refuse a committed T3 catalog snapshot when its `parentThreadId` or `providers` key is written with a JSON escape, not only when the key text is literal.
- Refuse an em dash, or an en dash outside a numeric range, in the pstack-t3 documentation and skill text the build scans, rewrite those dashes into prose punctuation when `scripts/catalog.py` writes `docs/skills.md`, and replace the dashes in the budget labels in `t3/setup.md`.
- Shorten `AGENTS.md` and point contributors to `scripts/build.py` for the layout and to the runtime and vocabulary for porting guidance.
- Let the queue drop size-baseline entries for files that no longer exist.
- Refuse dropping a relative or below-ceiling size-baseline entry whose file is gone while another kept relative entry is measured against it, judge a file replaced by a directory by its contents, and treat a key Git cannot receive as a missing file in the staged and candidate checks instead of crashing them.
- Remove the dead Orchestrate size-baseline entry and report entries that name a missing file or a missing reference in the check.
- Describe the absent-file removal allowance, the retained-reference refusal, and the dead-entry report in `t3/added/landing/size-limit.md`.
- Make `scripts/build.py` stop with `build: missing <path>` and a non-zero exit, instead of a `FileNotFoundError` traceback, when a required source such as `t3/setup.md` or `t3/runtime.md` is absent.
- Fix catalog merges when a provider has a null model list. Reject malformed provider and model records before writing the catalog.
- Drop the exact invalid role option even when its name contains an equals sign. Report mixed boolean and string choices without crashing.
- Skip ignored local files in the home path check. Keep checking tracked files and new source files.
- Count installed, foreign and missing skills in one pass during doctor.
- Restore the previous skills tree immediately if the build cannot rename the new tree into place.
- Use the agent directly for routine work. Ask `$pstack-run` for a check receipt, independent review or a recoverable handoff. Check required capabilities and handoff evidence against the current Git revision with `route.py`.
- Plan local changes with fewer Git calls. Resolve related roles together and prefer a permitted replacement model that supports the requested options when a configured model disappears.
- Let `$pstack-run` infer scope, suggest Python tests from imports and recover interrupted checks at the same revision. Use a private cache to speed up repeated test selection.

- Compare standalone Astra, a short prompt, the full workflow and the local checker with `scripts/compare_workflows.py`. The trials did not establish a repeatable advantage for the full workflow.

## Archive

- [0.10.3](docs/changelog/0.10.3.md)
- [0.10.2](docs/changelog/0.10.2.md)
- [0.10.1](docs/changelog/0.10.1.md)
- [0.10.0](docs/changelog/0.10.0.md)
- [0.9.0](docs/changelog/0.9.0.md)
- [0.9.0-2](docs/changelog/0.9.0-2.md)
- [0.9.0-3](docs/changelog/0.9.0-3.md)
- [0.9.0-4](docs/changelog/0.9.0-4.md)
- [0.8.0](docs/changelog/0.8.0.md)
- [0.8.0-2](docs/changelog/0.8.0-2.md)
- [0.8.0-3](docs/changelog/0.8.0-3.md)
- [0.8.0-4](docs/changelog/0.8.0-4.md)
- [0.8.0-5](docs/changelog/0.8.0-5.md)
- [0.8.0-6](docs/changelog/0.8.0-6.md)
- [0.8.0-7](docs/changelog/0.8.0-7.md)
- [0.8.0-8](docs/changelog/0.8.0-8.md)
- [0.7.0](docs/changelog/0.7.0.md)
- [0.7.0-2](docs/changelog/0.7.0-2.md)
- [0.7.0-3](docs/changelog/0.7.0-3.md)
- [0.7.0-4](docs/changelog/0.7.0-4.md)
- [0.6.0](docs/changelog/0.6.0.md)
- [0.6.0-2](docs/changelog/0.6.0-2.md)
- [0.5.0](docs/changelog/0.5.0.md)
- [0.5.0-2](docs/changelog/0.5.0-2.md)
- [0.5.0-3](docs/changelog/0.5.0-3.md)
- [0.5.0-4](docs/changelog/0.5.0-4.md)
- [0.4.0](docs/changelog/0.4.0.md)
- [0.4.0-2](docs/changelog/0.4.0-2.md)
- [0.3.0](docs/changelog/0.3.0.md)
- [0.3.0-2](docs/changelog/0.3.0-2.md)
- [0.2.0](docs/changelog/0.2.0.md)
- [0.2.0-2](docs/changelog/0.2.0-2.md)
- [0.1.0](docs/changelog/0.1.0.md)
