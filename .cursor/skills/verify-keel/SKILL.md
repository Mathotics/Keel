---
name: verify-keel
description: Verifies a Keel change with the repo's real bar: iterate with the matching suite, then run poe check, poe audit when pyproject.toml changed, the matching security scan when shipping code changed, mobile npm test and the Android emulator loop when the phone app changed. Use when a change is done, when checking work before commit or push, or when the user asks to verify, test, or run poe check.
---

# Verify Keel

This skill is the Keel verification guide. Use it while iterating and again before treating a change as done.

Run commands from the repository root in this checkout's virtual environment. See [Contributing](../../../.github/CONTRIBUTING.md).

## While iterating

Run the smallest command that covers the edit. Do not treat a green iterate command as done.

| Change | Iterate with |
| --- | --- |
| Python domain, services, or helpers | `poe test-unit` |
| Pages, API, or CLI wiring | `poe test-integration` or `poe test-system` for the touched suite |
| Import direction under `src/keel` | `poe lint-imports` |
| Types | `poe mypy` |
| Format or lint | `poe lint`, `poe format-check`, `poe isort-check` |
| Python shipping code | `poe scan-python` |
| `assets/js` | `poe scan-browser` |
| Phone shipping JavaScript | `poe scan-phone` |
| Phone app logic | `npm test` from `mobile/` |
| Browser Markdown editor | covered by unit tests; `tests/js` needs `npm ci --prefix tests/js` when that directory is missing |

`poe test` is the full pytest run at 90% coverage. Use it when the iterate suites are green and you are ready for the done bar.

## When a change is done

A change is done only after these pass:

1. **`poe check`** — every pre-commit hook on all files (Ruff, isort, mypy, Import Linter, the three code scans, unit tests), then the full pytest run at 90% coverage of `keel`. A green `git commit` is not a green `poe check`.
2. **`poe audit`** when `pyproject.toml` changed. The audit needs PyPI and stays out of `poe check`.
3. **The matching scan** when shipping code changed, if you need to re-run one app on its own: `poe scan-python`, `poe scan-browser`, or `poe scan-phone`. `poe check` already runs all three.
4. **`npm test` from `mobile/`** when the phone app changed.
5. **The Android emulator loop** when a `mobile/` screen or native behavior changed. Follow `.cursor/rules/android-emulator.mdc`. Exercise the changed screen. Push, biometrics, and exact alarms still need a physical phone; say so when the change depends on them.

If a web page changed, follow [web verification](../web-verification/SKILL.md): serve this worktree, sign in as `keel` / `keel`, exercise the changed page, check the no-JavaScript path, and check a phone-narrow viewport.

## Databases

Tests use their own temporary databases. Do not point verification at the shared development database, `%LOCALAPPDATA%\Keel\keel.db`, or the Pi. The emulator uses this checkout's `.local/keel.db`. Load sample data with `keel db sample --yes` only when that file is missing.

## Report

Say which commands ran, whether they passed, and any check you could not run (emulator, physical phone, PyPI audit). Do not declare the change done while a required command is red or skipped.
