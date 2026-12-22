# Check layer imports with Import Linter

* **Status:** Accepted
* **Date:** 2026-12-11

## Background

[Layered module structure](layered-module-structure.md) already says which Keel package may import which. Transport calls services, services call the domain and the database, and nothing calls upward. That record names the risk that the direction erodes when a route or a service reaches for a layer above it. Until now the only check was a reviewer noticing the import.

## Problem Statement

A new import can point the wrong way and still pass Ruff, mypy, and the tests. The suite does not read the dependency direction. A pull request can merge, and the deploy that waits on CI can install it, with the domain importing the database or a service importing FastAPI.

## Objective(s)

- Fail a commit and CI when an import breaks the layer direction.
- Keep that failure in the workflow Deploy already waits on.
- Give a local command that runs the same check.
- Keep the domain on the standard library, and keep FastAPI out of services.

## Scope and Deliverables

### In-Scope

- Import Linter in the development tools.
- Contracts in `pyproject.toml` for the packages under `src/keel`.
- A `poe lint-imports` task.
- A pre-commit hook that runs when the commit changes `src/keel` or `pyproject.toml`.
- The same check in CI, on the workflow Deploy waits for.
- Tests that the contracts pass, that `keel.domain` imports only the standard library, and that `keel.services` does not import FastAPI or Starlette.

### Out-of-Scope

- Moving the two imports the contract already has to ignore. Reminder wire models are built in the reminder service, and the series schema calls `cadence_summary` in the series service. Those stay until a later change removes them.
- Splitting `keel.db.session` off FastAPI. The request-scoped session is the place the database meets the request.
- Checking tests, the phone app, or the browser scripts. The contracts cover `keel` only.
- Installing the tool in production. `pip install -e .` does not include the `dev` extra.

### Deliverables

- `import-linter` 2.17 in the `dev` extra, the contracts, and `poe lint-imports`
- The pre-commit hook and the Import contracts step in [CI](../../.github/workflows/ci.yml)
- This record

## Technical Requirements

* **Must** check the import graph of `keel` with Import Linter on Python 3.12.
* **Must** fail when a module imports a layer above it, when two siblings in an independent layer import each other, or when a new top-level module under `src/keel` is not named in the contract.
* **Must** keep `keel.domain` free of other Keel modules. Paths, the version reader, and the domain may not import one another.
* **Must** keep `keel.services` and `keel.schemas` from importing each other, except the two imports listed in the contract.
* **Must** fail when an ignore in the contract no longer matches an import, so a removed exception cannot stay in the list.
* **Must** run the check from pre-commit when the commit includes a Python file under `src/keel` or `pyproject.toml`.
* **Must** run the check from `poe check`, because that runs every hook on all files.
* **Must** run `poe lint-imports` in the CI test job, on pull requests and on pushes to `main`.
* **Must** leave Deploy waiting on the CI workflow, so a broken contract blocks the Raspberry Pi update ([ADR 026](ADR-026.md)).
* **Must** keep the same command available locally as `poe lint-imports`.
* **Must** keep `keel.domain` importing only the standard library.
* **Must** keep FastAPI and Starlette out of `keel.services`.
* **Must Not** add Import Linter to the production install.
* **May** delete an ignore in the same change that removes the import it names.

## Consequences

* **Good:** A pull request that points an import upward fails before merge, and Deploy does not install it. The same command runs locally and names the chain.
* **Bad:** The two ignored crossings stay legal until someone removes them. A new top-level module has to be placed in the contract in the same change.
* **Risk:** An ignore that is wider than one module would hide a later crossing of the same kind. The list names the module on each side, and an ignore that matches nothing fails the check.

## System Design

### Technical Stack and Architecture

Import Linter 2.17 reads `[tool.importlinter]` in `pyproject.toml` and builds the import graph of the installed `keel` package. The hook uses the project environment (`language: system`), because the graph is the installed package, not a copy inside the hook.

The contract is one exhaustive layers list. Higher layers may import lower layers. Modules on the same line separated by `|` may not import each other. From highest to lowest:

1. `keel.app` and `keel.__main__`. The factory and the module entry do not import each other.
2. `keel.cli` and `keel.api`. The CLI loads the factory by name so a database command does not import the web app. The JSON API does not import the CLI.
3. `keel.web`. The API may render an HTML error page. Pages do not import the JSON API.
4. `keel.services` and `keel.schemas`. Peers. They share two imports, both listed as ignores: `keel.services.reminders` imports `keel.schemas.reminder`, and `keel.schemas.series` imports `cadence_summary` from `keel.services.series`.
5. `keel.db`. Models and the session. The session imports FastAPI's request so one transaction spans the request. Services do not import that type.
6. `keel.settings`. Configuration. The database may read it. Settings do not import the database.
7. `keel.paths`, `keel.version`, `keel.domain`, and `keel.serve_lock`. Leaves. The domain imports only the standard library, which the unit tests check, because the layers contract does not see third-party libraries. The serve lock is a leaf too: the CLI may take it, and it imports only the standard library.

`poe check` runs the hook with every file, so it runs the contracts even when the change is outside `src/keel`. The CI test job also runs `poe lint-imports` on its own, then the full suite. The CI pre-commit job runs the hook with the others.

### UML Diagrams

```mermaid
flowchart TD
  app["keel.app | keel.__main__"]
  entry["keel.cli | keel.api"]
  web["keel.web"]
  application["keel.services | keel.schemas"]
  db["keel.db"]
  settings["keel.settings"]
  leaves["keel.paths | keel.version | keel.domain | keel.serve_lock"]
  app --> entry
  entry --> web
  web --> application
  application --> db
  db --> settings
  settings --> leaves
```

A higher box may import a lower box. Two names in one box may not import each other, aside from the two ignores inside services and schemas.

## Supporting Documentation

* [Layered module structure](layered-module-structure.md)
* [Module layout](../design/module-layout.md)
* [CI workflow](../../.github/workflows/ci.yml)
* [Contributing](../../.github/CONTRIBUTING.md)
* [Import Linter](https://import-linter.readthedocs.io/)
