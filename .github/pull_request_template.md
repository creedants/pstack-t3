<!-- Adapted from https://github.com/pingdotgg/t3code/blob/3c7cb963a73ec0cdcde56a443181a7efbc37289b/.github/pull_request_template.md
Read CONTRIBUTING.md. Use a plain conventional commit title, such as
"fix(install): preserve existing skill links". Cover one problem per PR, including drafts. -->

## Problem

<!-- Explain the need in one or two sentences. For a bug, give expected and
observed behavior, reproduction steps and relevant environment details. -->

## Change

<!-- Explain how the change solves the problem. -->

## Scope

<!-- Link the issue or request when available. Explain why the affected parts
belong together. Split unrelated changes. Preserve contributor credit. -->

**Risk** <!-- Say what could break and who would notice, or explain why risk is low. -->

**How to revert** <!-- Give the command or steps. Cover any installed files,
external state, migrations or release tags that a git revert would miss. -->

## Verification

<!-- Name the focused checks, observed results and anything unverified.
For skill behavior changes, name the provider that led the T3 thread and what it did.
For UI changes, include before/after screenshots and a short recording when
motion or interaction matters. Link or embed evidence. Keep PR-only assets out of Git. -->

- [ ] `python3 scripts/build.py` passes and any regenerated `skills/` files are committed.
- [ ] `python3 scripts/run_tests.py` passes.
- [ ] No hand edits to `vendor/` or `skills/`.
- [ ] User-facing changes have a fragment in `changes/<encoded branch>.md` per `CONTRIBUTING.md`.

<!-- For agent work, end with the actual model and harness for each role.
Coordinated by <provider/model>. Written by <provider/model>. Reviewed by <provider/model>.
Omit roles no model performed. -->
