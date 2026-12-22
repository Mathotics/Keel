# Contributing to Keel

Keel is proprietary. [LICENSE](../LICENSE) requires prior written permission from the copyright holder before you copy or modify it, so code comes from the copyright holder and the collaborators he has invited. Anyone running Keel can still report a problem or propose a change.

This guide is the checklist for a change from ticket to production, and it is the long form of the Contributing section in the [README](../README.md). The [Code of Conduct](../CODE_OF_CONDUCT.md) covers how people behave in issues, pull requests, and other project spaces.

## Where work comes from

Planned work lives in the **KEEL** project of the running Keel instance. A branch, its commits, and its pull request all name the same key, so file the item first when the work does not have one yet.

GitHub issues are the inbox rather than the plan. The [bug report and feature request forms](https://github.com/Mathotics/Keel/issues/new/choose) let someone running Keel describe a problem without access to the tracker. Turn such an issue into a KEEL item before starting on it, and close the GitHub issue once that item ships.

A security flaw is not a GitHub issue. Report it in private, as [SECURITY](../SECURITY.md) describes. A barrier to using Keel with a keyboard, a screen reader, or a phone is a normal bug. The [accessibility statement](../ACCESSIBILITY.md) says what the product does today and what to include in that report.

## Set up a checkout

Run the onboarding script for your shell once per checkout. It creates `.venv`, installs the package in editable mode with the `dev` extra, installs the git hooks, and copies `.env.example` to `.env`.

```powershell
.\scripts\onboard.ps1
.\.venv\Scripts\Activate.ps1
```

```bash
./scripts/onboard.sh
source .venv/bin/activate
```

Then bring the local database up to the current schema. `keel serve` refuses to start against an out-of-date one.

```powershell
keel db upgrade
```

## Branch

Branch from `main` and name the branch after the Keel key, for example `KEEL-45`. One ticket per branch.

[`scripts/deploy-worktree.ps1`](../scripts/deploy-worktree.ps1) (and the `.bat` and `.sh` siblings) creates the branch as a git worktree and onboards it in one step, which keeps the main checkout free:

```powershell
.\scripts\deploy-worktree.ps1 KEEL-45
```

[`scripts/delete-worktree.ps1`](../scripts/delete-worktree.ps1) (and the `.bat` and `.sh` siblings) removes that worktree directory and its local branch:

```powershell
.\scripts\delete-worktree.ps1 KEEL-45
```

`--force` discards uncommitted changes and deletes a branch that is not fully merged. A remote branch is left in place.

[`scripts/prune-worktrees.ps1`](../scripts/prune-worktrees.ps1) (and the `.bat` and `.sh` siblings) removes managed worktrees and local branches that are already merged into the default branch:

```powershell
.\scripts\prune-worktrees.ps1 --dry-run
```

`--stale` also selects worktrees and branches whose latest commit is at least 90 days old. `--force` discards uncommitted changes and deletes an unmerged branch selected by `--stale`. Onboarding adds the `prune-worktrees` git alias. Remote branches are left in place.

## Make the change

A few rules hold across the codebase:

- **Version number.** Git tags are the only stored copy. Read the running version through `keel.version.package_version()`; never copy the literal into `pyproject.toml`, Python, templates, tests, or docs. See [package version](../docs/version.md), [Version from git tags](../docs/adr/version-from-git-tags.md), and [ADR 002](../docs/adr/persistent-version-footer.md).
- **Schema changes.** After editing a model, generate the migration with `keel db revision -m "describe the change"` and read the generated file before committing it.
- **Secrets.** `.env`, API tokens, database files, and signing keystores stay out of git. They are in [`.gitignore`](../.gitignore) for a reason.
- **Behavior decisions.** A change that settles how Keel behaves belongs in an ADR under [`docs/adr/`](../docs/adr/) alongside the code, and the architecture and design documents it affects should move with it.

## Check before you push

```powershell
poe check
```

That runs every pre-commit hook over all files — Ruff, isort, mypy, Import Linter, the three code scans, and the unit tests — then the full pytest run, which must hold **90%** coverage of `keel`. `git commit` runs the hooks without the full suite, so a green commit is not yet a green `poe check`.

Import Linter runs on commit when the commit includes a Python file under `src/keel` or `pyproject.toml`. It checks that layers import only downward, as [module layout](../docs/design/module-layout.md) describes. `poe lint-imports` runs that check on its own. CI runs it in the test job before the full suite.

Each code scan runs on commit only when that commit includes a file the scan covers, and is skipped otherwise. The Python scan covers `src/keel` and `scan/python.json`. The browser scan covers `assets/js` and `scan/browser.json`. The phone scan covers the phone app's shipping JavaScript and `scan/phone.json`, and a phone test does not count. A change to `scripts/code_scan.py` runs all three. A change to `scan/package.json` or its lockfile runs the browser and phone scans. `deploy-worktree` runs `npm ci --prefix scan` after onboard. The browser and phone scans install those same tools from `scan/package-lock.json` the first time they run if `scan/node_modules` is still missing. That directory is not in git. `poe scan-python`, `poe scan-browser`, and `poe scan-phone` run one scan on their own.

CI also runs `poe audit`, which checks the application dependencies for known vulnerabilities. It needs network access to PyPI, so it stays out of `poe check` and out of the git hooks. Run it before you push when you have changed `pyproject.toml`.

CI also runs the three code scans as their own jobs. Each one fails on a high or critical finding. Lower findings are printed and do not fail the check. Tests are not scanned. A waiver is a suppression the scanner reads, placed with that finding, and it names the finding and why:

```python
call()  # nosec B602 # the command list is constant
```

```javascript
// eslint-disable-next-line security/detect-eval-with-expression -- name is a fixed field
eval(name);
```

A rule turned off for a whole app is listed with a reason in that app's file only: `scan/python.json`, `scan/browser.json`, or `scan/phone.json`.

Tests are grouped by suite, and the pytest marker comes from the directory name:

| Suite | Directory | Task |
| --- | --- | --- |
| Unit | `tests/unit/` | `poe test-unit` |
| Integration | `tests/integration/` | `poe test-integration` |
| System | `tests/system/` | `poe test-system` |
| All | `tests/` | `poe test` |

## Commit

Write the subject as a sentence that says what the change does and why it was worth doing, starting with the Keel key:

```
KEEL-45 Add a contribution guide and pull request template so a change has one checklist from ticket to deploy.
```

## Open the pull request

Push the branch and open a pull request against `main`. [The template](PULL_REQUEST_TEMPLATE.md) fills itself in; keep the sections that apply and delete the rest.

CI ([`.github/workflows/ci.yml`](workflows/ci.yml)) runs what `poe check` runs as two parallel jobs, the hooks in `pre-commit` and the full suite at 90% coverage in `test`, plus `poe audit` and the three code scans, on every pull request. Each check runs once: the `pre-commit` job skips the unit-test and scan hooks, because `test` and the scan jobs run them. All of them have to pass before merge. A new push to a pull request cancels the run for the push before it.

**Merging to `main` deploys.** Every push to `main` that passes CI updates the production Raspberry Pi with no further step ([ADR 026](../docs/adr/ADR-026.md)). Treat a merge as a release: the schema migration has to be safe against the live database, and nothing half-finished should land.

After the merge, move the Keel item to its finished status.
