# Working on pstack-t3

pstack-t3 is Lauren Tan's pstack, ported to run natively in T3 Code on any provider through T3's orchestrator V2 tools.

## Layout

`scripts/build.py` lists every layer it renders, such as `t3/runtime.md` to `skills/pstack-runtime/SKILL.md`. `skills/` is generated, so run `python3 scripts/build.py` after editing `t3/`. `vendor/pstack/` is upstream. Never edit it, because `scripts/sync_upstream.py` replaces it.

## Porting an upstream file

Start from the upstream file and change only what T3 changes. Upstream's rules, steps, voice, and rigor carry over unchanged. A port that rewrites the engineering content is a regression.

1. Copy `vendor/pstack/skills/<path>` to `t3/overrides/<path>`.
2. Replace each Cursor mechanism with its T3 equivalent from `t3/runtime.md` and `t3/added/pstack-runtime/vocabulary.md`.
3. Link the runtime where a step needs it, for example `../pstack-runtime/SKILL.md` from a SKILL.md. Never paste runtime content.
4. Keep tool names unprefixed, as in `delegate_task`.
5. Run `python3 scripts/build.py`.
6. Run `python3 scripts/build.py --update-lock` only after reviewing each override or persona against its current vendored counterpart, and confirm any counterpart that is absent.

`python3 scripts/sync_upstream.py --check` lists upstream changes. `--merge` writes a three-way merge of each changed override or persona. A clean merge is not a review, so check each merged file before step 6.

## Writing style

Follow upstream's. Short declarative sentences, no mid-sentence colons, no hedging. Name a concrete tool, path, or check.

## Tests

```bash
python3 scripts/run_tests.py
python3 scripts/build.py
```

Never commit credentials, transcripts, local configs, catalog snapshots, or thread IDs.
