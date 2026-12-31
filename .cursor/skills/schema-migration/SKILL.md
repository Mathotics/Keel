---
name: schema-migration
description: Generates and reviews a Keel Alembic revision after a model edit, upgrades only this worktree's database, and keeps the revision safe for production because merge to main deploys. Use when editing SQLAlchemy models, changing the schema, or when the user mentions keel db revision, migrations, or Alembic.
---

# Schema migration

After a model edit, generate the revision, read it, and upgrade only this checkout's database.

See [Contributing](../../../.github/CONTRIBUTING.md), [data model](../../../docs/design/data-model.md), [SQLite, SQLAlchemy, and Alembic](../../../docs/adr/sqlite-sqlalchemy-alembic.md), and [Worktree-local development database](../../../docs/adr/worktree-local-database.md).

## Generate

Work from this checkout's `.venv`. Confirm `.env` points `KEEL_DATABASE_URL` at this worktree's `.local/keel.db` before any upgrade. If that variable is unset, stop: the default file is the shared development database.

```powershell
keel db revision -m "describe the change"
```

Read the new file under `migrations/versions/` before treating the change as done. Autogenerate misses some changes, notably `CHECK` constraints. SQLite column alterations need batch operations. Keep `upgrade` and `downgrade` aligned with the rest of the tree.

## Revision ids

Keel revisions are a single chain: `revision` and `down_revision` continue this branch's head, and filenames follow `NNNN_slug.py`.

Two branches can invent the same revision id with different contents. Each worktree upgrades only its own file, so they do not collide locally, and the duplicate id is still a problem when those branches merge.

Before generating, and again before commit:

1. Read the current head in this checkout
2. Check `origin/main` and the other worktrees under `<main-repository>.worktrees` for a revision this branch does not have
3. If another branch already used the next id, or `main` grew a new head, rebase this revision onto the real head and give it an unused id

Do not leave two heads. Do not reuse an id that exists on another branch with different contents.

## Upgrade

Upgrade only this worktree's database:

```powershell
keel db upgrade
```

Do not upgrade, stamp, or overwrite the shared development database, `%LOCALAPPDATA%\Keel\keel.db`, or the Pi. Tests use their own temporary databases.

## Production

A merge to `main` deploys production, and deploy runs `keel db upgrade` against the live database. The revision must be safe on that file: existing rows stay valid, new constraints match stored values, and a downgrade is present when the rest of the tree has one.

Update [data model](../../../docs/design/data-model.md) in the same change when the schema it describes has moved.
