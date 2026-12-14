# pstack-t3 1.0.0 release candidate

Upgrade from 0.10.3. Read the [architecture audit](architecture-audit-1.0.md) for the changes to routing, scheduling and recovery.

Stable check: T3 Code 0.1.16 passed

The isolated stable test verified a fresh configuration, 20 roles, two live provider smoke tests, routine planning and escalation on a security edit. An existing role set referred to providers unavailable in the isolated environment. Setup refused that write. Review provider availability before migrating a role set.

## New

- Start bounded work with `$pstack-run`. It groups paths by implementation area, keeps one writer for local routine changes and requires independent review for consequential work. Explicit playbooks and project requirements still apply.
- Use `--adaptive` to request effort guidance and resolve pending roles. The host still controls model settings and launches. See the [eight isolated trials](roadmap-7-validation.md) before choosing a default.
- With `--history` and `--task-class`, compare paired outcomes for the current model before choosing low effort. The planner never switches providers on its own.
- Use `startable --balance` to favor prerequisites and share capacity across goals within the same priority. Omit the flag to retain filing order.
- Ask for focused Python tests when dependencies are unclear. The optional import cache lives outside the checkout. It stores paths, hashes and imports. Suggested tests run before the required suite.
- Resume an interrupted handoff with the same base and delivery limit. Failed provider checks lose their pass. Review, completion and CI always need current confirmation. Use `--recover-to` for a fresh private file outside the checkout. Record the resolution of each outstanding provider or CI incident before verification.
- Fresh installs link [five primary skills](../README.md#quick-start). Add extras with `--skill NAME`. Run `python3 scripts/install.py --full --verify` for all skills. Existing full installs stay full. Verification also warns about retired links even when all current skills are installed. Paired benchmarks now report outcome counts and percentage changes. Use `--strict-quality` to reject a defect or intervention increase on any matched task.

## Fixed

- A missing configured model now prefers a permitted replacement that supports the requested options. Review role notes for substitutions after catalog changes.
- Planner inspection retains both sides of renames, untracked paths and staged changes reversed on disk. The runtime loads detailed delegation and recovery instructions when needed.
- Build and checkout checks avoid duplicate scans and report missing inputs and malformed catalogs more clearly.

## Before you upgrade

Release remains on hold until [two independent comparisons](engineering-evidence.md#release-criteria) demonstrate a consistent benefit over standalone Astra. The stable check alone cannot qualify 1.0.

1. Record the current checkout revision with `git rev-parse HEAD`. Finish active work or preserve its base, handoff and review requirements. Keep existing role files and installation ownership records.
2. After publication, update a clean checkout to the reviewed release tag. Use Git, Python 3.10 or later and a supported T3 Code build. Run `python3 scripts/install.py --dry-run` in that checkout. Resolve conflicts before changing links. Replacement moves existing copies aside and requires an explicit decision.
3. Run `python3 scripts/install.py --verify`. Restrict both commands with the same `--harness` or `--project` options if you use a narrower installation. An exit of 3 means a step was skipped. Inspect the skipped lines and run `python3 scripts/install.py doctor` after resolving them.
4. Open a new T3 thread for skill discovery. Existing `$poteto-mode` requests, role files and coordinator stores need no conversion. Try `$pstack-run` on an understood local task. No switch to a different language runtime is required.
5. Benchmark JSON adds outcome counts and a nullable `change_pct`. Planner clients can keep explicit scopes and the default JSON format. Opt into `--brief` only when the client accepts a shorter successful direct plan. New automatic plans may request review when paths cross implementation areas. See [validation](roadmap-3-validation.md) for the limits of the current evidence.

### Rollback

Resolve open incidents before returning to an older planner. Keep the installed checkout in place. Before switching back, use `python3 scripts/install.py uninstall --dry-run` with the original scope and inspect the planned restorations. If safe, uninstall with that scope, restore the recorded revision in a clean checkout, then use its installer and doctor. Do not delete ownership files, unrelated links or backups. Revalidate interrupted work against its original base. Never reuse a verdict at another head.
