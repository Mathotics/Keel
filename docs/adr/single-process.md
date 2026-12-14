# Run Keel as one process

* **Status:** Accepted
* **Date:** 2026-12-07

## Background

Keel is a self-hosted tracker for one owner and a couple of collaborators. Persistence is one SQLite file ([SQLite, SQLAlchemy, and Alembic](sqlite-sqlalchemy-alembic.md)), and production is already described as one Uvicorn process ([ADR 026](ADR-026.md)). `keel serve` is that process. Sign-in lockout counts live in memory ([Password login](password-login.md)), as does the cached Firebase access token, and the lifespan task in `keel.app` is the only poller for sprint catch-up, notification dispatch, and request-log retention.

## Problem Statement

Nothing stopped a second process from serving the same database. Uvicorn also reads `WEB_CONCURRENCY` when `keel serve` does not pass a worker count, so one command could start several workers. Each worker would keep its own sign-in failure list, its own phone-token cache, and its own poller. Login lockout would no longer hold, phone sends could mint a token per worker, and two pollers would advance sprints and send notifications twice. SQLite can tolerate overlapping readers, but it does not make that in-memory state consistent.

## Objective(s)

- Keep one `keel serve` as the only process for a database file.
- Make a second start fail in the CLI instead of silently splitting that state.
- Leave the in-memory state where it is.

## Scope and Deliverables

### In-Scope

- An ADR that records the single-process constraint.
- `keel serve` starts one Uvicorn worker and ignores `WEB_CONCURRENCY`.
- A lock file beside the database so a second `keel serve` on that file exits.

### Out-of-Scope

- Moving the sign-in counter, the phone-token cache, or the poller into the database.
- Electing a leader across hosts.
- Stopping a direct `uvicorn` command that bypasses `keel serve`. That command is not a supported way to run Keel.

### Deliverables

- This record.
- `keel serve` refuses to start when another process already holds the lock for the database file.
- Tests for the lock and for the CLI refusal.

## Technical Requirements

* **Must** run `keel serve` as one Uvicorn worker, including when `WEB_CONCURRENCY` is set.
* **Must** take an exclusive lock beside a file database before serving, and refuse to start when another process holds it.
* **Must** release that lock when the process exits, including a crash, so the next start is not stuck.
* **May** serve two different database files from two processes.
* **May** skip the lock when the database is in memory, because those processes do not share state or a file.
* **Must Not** externalize the sign-in counter, the Firebase token cache, or the background poller as part of this decision.

## Consequences

* **Good:** Sign-in lockout, phone-token reuse, and the poller stay in the one process that already owns them. A second `keel serve` stops with an explanation instead of double-sending mail or splitting the lockout.
* **Bad:** One machine cannot run two workers against the same file to spread load. Reload still restarts that one process.
* **Risk:** Starting Uvicorn by hand, without `keel serve`, skips the lock. The documented command is `keel serve`. A crashed process releases the lock because the operating system owns it, so a leftover `.serve.lock` file does not by itself block the next start.

## System Design

### Technical Stack and Architecture

`keel serve` checks the schema, then locks `<database>.serve.lock` with a non-blocking exclusive lock (`msvcrt` on Windows, `flock` elsewhere). It then calls Uvicorn with `workers=1`. The lock handle stays open until Uvicorn returns. In-memory databases have no file to lock. The poller remains the lifespan task in `keel.app`.

### UML Diagrams

```mermaid
flowchart TD
  serve["keel serve"] --> schema{"Schema at head?"}
  schema -->|no| upgrade["Exit and ask for keel db upgrade"]
  schema -->|yes| file{"Database is a file?"}
  file -->|no| worker["Start one Uvicorn worker"]
  file -->|yes| lock{"Lock file free?"}
  lock -->|no| busy["Exit: already serving this database"]
  lock -->|yes| worker
```

## Supporting Documentation

* [SQLite, SQLAlchemy, and Alembic](sqlite-sqlalchemy-alembic.md)
* [Password login](password-login.md)
* [ADR 026](ADR-026.md)
