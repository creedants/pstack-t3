# Working on pstack-t3

pstack-t3 is Lauren Tan's pstack, ported to run natively in T3 Code on any provider through T3's orchestrator V2 tools.

## Layout

`scripts/build.py` lists every layer it renders, such as `t3/runtime.md` to `skills/pstack-runtime/SKILL.md`. `skills/` is generated, so run `python3 scripts/build.py` after editing `t3/`. `vendor/pstack/` is upstream. Never edit it, because `scripts/sync_upstream.py` replaces it.

## Porting an upstream file

Start from the upstream file and change only what T3 changes. Upstream's rules, steps, voice, and rigor carry over unchanged. A port that rewrites the engineering content is a regression.

1. Copy `vendor/pstack/skills/<path>` to `t3/overrides/<path>`.
2. Replace Cursor mechanisms using `t3/runtime.md` and `t3/added/pstack-runtime/vocabulary.md`. Use a read-only brief for `readonly` and `pstack-author-skill` for `create-skill`. Remove hard-coded model defaults and family-prefix fallbacks in favor of the runtime's Roles policy. Use `deslop`, `control-ui`, and `control-cli` if installed. Name their fallbacks using `t3/overrides/poteto-help/SKILL.md`.
3. Link the runtime by relative path where a step needs it. Use `../pstack-runtime/SKILL.md` from a SKILL.md and `../../pstack-runtime/SKILL.md` from a playbook. Never paste runtime content.
4. Keep tool names unprefixed, as in `delegate_task`.
5. Run `python3 scripts/build.py`.
6. Before `python3 scripts/build.py --update-lock`, review each override or persona against its current vendored counterpart. Confirm the absence of either file if missing.

`python3 scripts/sync_upstream.py --check` lists upstream changes. `--merge` writes clean three-way merges and reports other outcomes. Review each merged file for new Cursor mechanisms before step 6. Run `python3 scripts/build.py --skip-lock` to check for leftovers while the lock is stale.

## Writing style

Follow upstream's style. Write short declarative sentences with no mid-sentence colons or hedging. Keep long dashes out of authored prose that `scripts/_check/wording.py` skips. Name a concrete tool, path, or check in every instruction.

## Pull requests

Read [CONTRIBUTING.md](CONTRIBUTING.md) before filing. Use the [GitHub PR template](.github/pull_request_template.md) for drafts and ready PRs, including bodies supplied to `pull_request_create` or `gh pr create`. Use a plain conventional commit title. Keep the four headings in order. Replace prompts with evidence and check only completed items. Preserve human credit. End with the actual coordinator, writer and reviewer as `provider/model`. Omit roles no model performed. Leave any `Kind` trailer to the queue.

## Tests

```bash
python3 scripts/run_tests.py
python3 scripts/build.py
```

Never commit credentials, transcripts, local configs, catalog snapshots, or thread IDs.
