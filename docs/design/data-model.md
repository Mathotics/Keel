# Data model

The physical schema behind the conceptual [domain model](../architecture/domain-model.md). Storage decisions are recorded in [ADR 007](../adr/sqlite-sqlalchemy-alembic.md); the rules the constraints enforce come from [ADR 012](../adr/issue-realization.md), [ADR 013](../adr/planning-realization.md), [ADR 014](../adr/cross-project-dependencies.md), and [ADR 030](../adr/ADR-030.md).

All tables live in one SQLite file. Every connection sets `PRAGMA foreign_keys=ON`, without which SQLite silently ignores foreign keys.

## Entity relationships

```mermaid
erDiagram
  users ||--o{ issues : "reports"
  users ||--o{ issues : "is assigned"
  users ||--o{ issues : "approves"
  users ||--o{ comments : "authors"
  users ||--o{ auth_sessions : "signs in"
  users ||--o{ api_tokens : "issues"
  users ||--o{ request_logs : "makes"
  projects ||--o{ issues : "contains"
  projects ||--|| boards : "has"
  projects ||--o{ sprints : "has"
  projects ||--o{ note_sections : "has"
  note_sections ||--o{ note_pages : "holds"
  note_pages ||--o{ note_comments : "carries"
  users ||--o{ note_comments : "authors"
  issues ||--o{ issues : "parent of"
  sprints ||--o{ issues : "schedules"
  issues ||--o{ comments : "carries"
  issues ||--o{ issue_history : "records"
  issues ||--o{ issue_labels : "tagged by"
  labels ||--o{ issue_labels : "names"
  issues ||--o{ dependencies : "is source of"
  issues ||--o{ dependencies : "is target of"
```

## Conventions

* Primary keys are `INTEGER PRIMARY KEY`, SQLite's rowid alias.
* Timestamps are stored in UTC. `created_at` and `updated_at` are timestamps; sprint `starts_on` and `ends_on` are dates.
* Enumerated values are stored as lowercase strings guarded by `CHECK` constraints, not as foreign keys. Board columns are generated from the code enumeration and are not stored ([ADR 013](../adr/planning-realization.md)).
* Text columns that represent "no value entered" use `NOT NULL DEFAULT ''` rather than allowing null, so queries need no null handling.
* Deletion behaviour is enforced in services so users receive coded errors; the `ON DELETE` clauses below are a backstop, not the primary mechanism ([ADR 012](../adr/issue-realization.md)).

## Tables

### user_widgets

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `user_id` | INTEGER | not null, references `users(id)` `ON DELETE CASCADE` |
| `widget_type` | TEXT | not null, `sql_table`, `sql_pie`, `sql_bar`, `sql_line`, or one inbox type (`now`, `due`, `week`, `month`, `starting`, `assigned`, `blocked`, `sprint`, `waiting`, `completed`) |
| `title` | TEXT | not null |
| `sql_encrypted` | TEXT | not null, Fernet token; never returned by the query call |
| `configuration` | TEXT | not null, JSON row limit and auto-refresh |
| `position` | INTEGER | not null |
| `layout` | TEXT | not null, JSON width and height |
| `created_at` | TIMESTAMP | not null |
| `updated_at` | TIMESTAMP | not null |

A person reads and writes only their own rows. One person may own at most one widget of each inbox type ([Home page widgets](../adr/home-page-widgets.md)).

### home_widget_seeds

| Column | Type | Constraints |
| --- | --- | --- |
| `user_id` | INTEGER | primary key, references `users(id)` `ON DELETE CASCADE` |

A row means that person's default inbox widgets have been written once. Deleting every widget does not remove this mark, so Home stays empty until the person adds widgets again.

### users

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `username` | TEXT | not null, unique on `lower(username)` |
| `display_name` | TEXT | not null, unique |
| `password_hash` | TEXT | nullable until a password is set |
| `email` | TEXT | not null, default `''`, unique on `lower(email)` when not blank |
| `first_name` | TEXT | not null, default `''` |
| `last_name` | TEXT | not null, default `''` |
| `date_of_birth` | DATE | nullable |
| `created_at` | TIMESTAMP | not null |
| `updated_at` | TIMESTAMP | not null |

A user is refused deletion while referenced as a reporter, assignee, or comment author (`user.in_use`), and a signed-in person cannot delete themselves (`user.self`). The referencing foreign keys use `ON DELETE RESTRICT`. `password_hash` is an Argon2id string and is never returned by the API. Sign-in is decided in [Password login](../adr/password-login.md); the field list is in [User profile](user-profile.md).

### auth_sessions

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `user_id` | INTEGER | not null, references `users(id)` `ON DELETE CASCADE` |
| `token_hash` | TEXT | not null, unique |
| `created_at` | TIMESTAMP | not null |
| `expires_at` | TIMESTAMP | not null |
| `last_seen_at` | TIMESTAMP | not null |

The browser cookie stores the random token. The row stores its SHA-256 hash. Sessions last 14 days from creation.

### api_tokens

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `user_id` | INTEGER | not null, references `users(id)` `ON DELETE CASCADE` |
| `label` | TEXT | not null |
| `token_prefix` | TEXT | not null |
| `token_hash` | TEXT | not null, unique |
| `created_at` | TIMESTAMP | not null |
| `last_used_at` | TIMESTAMP | nullable |
| `revoked_at` | TIMESTAMP | nullable |

The secret is returned once, at creation. Later reads show `token_prefix` only. A revoked token no longer authenticates.

### password_reset_tokens

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `user_id` | INTEGER | not null, references `users(id)` `ON DELETE CASCADE` |
| `token_hash` | TEXT | not null, unique |
| `created_at` | TIMESTAMP | not null |
| `expires_at` | TIMESTAMP | not null |
| `used_at` | TIMESTAMP | nullable |

The email holds the random token. The row stores its SHA-256 hash. A newer unused request for the same person deletes the previous unused row. The link lasts one hour. Behavior is in [Email password reset](../adr/email-password-reset.md).

### projects

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `key` | TEXT | not null, unique, `CHECK` length between 2 and 10 |
| `name` | TEXT | not null |
| `description` | TEXT | not null, default `''` |
| `readme` | TEXT | not null, default `''` |
| `issue_seq` | INTEGER | not null, default 0 |
| `sprint_cadence` | TEXT | not null, default `'off'`, `CHECK` in (`off`, `weekly`, `two_weeks`, `monthly`, `every_n_days`) |
| `sprint_cadence_days` | INTEGER | nullable, `CHECK` null or `>= 1` |
| `sprint_ahead` | INTEGER | not null, default 0, `CHECK` between 0 and 12 |
| `auto_sprint_notice` | TEXT | not null, default `''` |
| `currency` | TEXT | not null, default `'USD'`, `CHECK` three uppercase letters |
| `created_at` | TIMESTAMP | not null |

`readme` is the project homepage body, stored as Markdown source and separate from the short `description` ([Project README homepage](../adr/project-readme.md)). `key` is uppercase and starts with a letter; the full pattern is validated in the schema layer, with length checked in the database. `issue_seq` is the per-project issue counter from [ADR 012](../adr/issue-realization.md), incremented in the same transaction that inserts an issue and never decremented, so numbers are not reused. `sprint_cadence` is off until the project opts in; `sprint_cadence_days` is the N for *every N days* ([ADR 019](../adr/auto-sprint-cadence.md)). `sprint_ahead` is how many upcoming sprints auto-sprint keeps planned (0 means create the next window only at rollover) ([Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)). `auto_sprint_notice` holds the last automatic open/close message for the sprints page. `currency` is the ISO code shown on cost amounts, `USD` until changed ([Project currency](../adr/project-currency.md)).

### note_sections

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `project_id` | INTEGER | not null, references `projects(id)` `ON DELETE CASCADE` |
| `title` | TEXT | not null |
| `position` | INTEGER | not null |

Sections are listed by `position`, then `id`. A new section is placed after the last one ([Project notes](../adr/project-notes.md)).

### note_pages

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `section_id` | INTEGER | not null, references `note_sections(id)` `ON DELETE CASCADE` |
| `title` | TEXT | not null |
| `body` | TEXT | not null, default `''` |
| `position` | INTEGER | not null |

`body` is Markdown source. Pages in a section are listed by `position`, then `id`.

### note_comments

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `page_id` | INTEGER | not null, references `note_pages(id)` `ON DELETE CASCADE` |
| `author_id` | INTEGER | nullable, references `users(id)` `ON DELETE RESTRICT` |
| `body` | TEXT | not null |
| `created_at` | TIMESTAMP | not null |

Index: `ix_note_comments_page_created` on (`page_id`, `created_at`). A comment is separate from the page body ([Project notes](../adr/project-notes.md)).

### boards

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `project_id` | INTEGER | not null, unique, references `projects(id)` `ON DELETE CASCADE` |
| `name` | TEXT | not null |

One row per project, created with the project. The unique constraint enforces the one-board rule of [ADR 013](../adr/planning-realization.md) while leaving room for the multiple boards [ADR 005](../adr/boards-sprints-and-backlog.md) permits later. Board columns are not stored.

### sprints

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `project_id` | INTEGER | not null, references `projects(id)` `ON DELETE CASCADE` |
| `name` | TEXT | not null |
| `goal` | TEXT | not null, default `''` |
| `state` | TEXT | not null, default `'planned'`, `CHECK` in (`planned`, `active`, `completed`) |
| `starts_on` | DATE | nullable |
| `ends_on` | DATE | nullable, `CHECK` null or not before `starts_on` |
| `created_at` | TIMESTAMP | not null |
| `completed_at` | TIMESTAMP | nullable |

Indexes and constraints:

* `ix_sprints_project_id` on (`project_id`)
* `uq_sprints_one_active` — a partial unique index on (`project_id`) `WHERE state = 'active'`, enforcing the single active sprint per project from [ADR 013](../adr/planning-realization.md)

### issues

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `project_id` | INTEGER | not null, references `projects(id)` `ON DELETE CASCADE` |
| `number` | INTEGER | not null |
| `type` | TEXT | not null, `CHECK` in (`epic`, `story`, `subtask`) |
| `title` | TEXT | not null |
| `description` | TEXT | not null, default `''` |
| `definition_of_done` | TEXT | not null, default `''` |
| `location` | TEXT | not null, default `''`, at most 300 characters |
| `target_release` | TEXT | not null, default `''`, at most 300 characters |
| `status` | TEXT | not null, default `'todo'`, `CHECK` in (`todo`, `in_progress`, `in_review`, `blocked`, `done`, `cancelled`) |
| `priority` | TEXT | not null, default `'p4'`, `CHECK` in (`p1`, `p2`, `p3`, `p4`, `p5`) |
| `impact` | TEXT | nullable, `CHECK` in (`critical`, `high`, `medium`, `low`) |
| `risk_assessment` | TEXT | nullable, `CHECK` in (`critical`, `high`, `medium`, `low`) |
| `parent_id` | INTEGER | nullable, references `issues(id)` `ON DELETE RESTRICT` |
| `sprint_id` | INTEGER | nullable, references `sprints(id)` `ON DELETE SET NULL` |
| `reporter_id` | INTEGER | nullable, references `users(id)` `ON DELETE RESTRICT` |
| `assignee_id` | INTEGER | nullable, references `users(id)` `ON DELETE RESTRICT` |
| `approver_id` | INTEGER | nullable, references `users(id)` `ON DELETE RESTRICT` |
| `estimate_minutes` | INTEGER | nullable, `CHECK` not negative |
| `remaining_minutes` | INTEGER | nullable, `CHECK` not negative |
| `spent_minutes` | INTEGER | nullable, `CHECK` not negative |
| `story_points` | INTEGER | nullable, `CHECK` not negative |
| `business_value` | INTEGER | nullable, `CHECK` not negative |
| `planned_value_cents` | INTEGER | nullable, `CHECK` not negative |
| `earned_value_cents` | INTEGER | nullable, `CHECK` not negative |
| `actual_cost_cents` | INTEGER | nullable, `CHECK` not negative |
| `start_at` | TIMESTAMP | nullable |
| `due_at` | TIMESTAMP | nullable, `CHECK` null or not before `start_at` |
| `series_id` | INTEGER | nullable, references `series(id)` `ON DELETE SET NULL` |
| `occurrence_on` | DATE | nullable |
| `former_series_title` | TEXT | nullable |
| `former_series_cadence` | TEXT | nullable |
| `client_key` | TEXT | nullable, unique, at most 64 characters |
| `created_at` | TIMESTAMP | not null |
| `updated_at` | TIMESTAMP | not null |

Indexes and constraints:

* `uq_issues_project_number` — unique on (`project_id`, `number`), backing the `KEY-123` identifier
* `ix_issues_project_status` on (`project_id`, `status`) for board rendering
* `ix_issues_project_created` on (`project_id`, `created_at`) for backlog ordering
* `ix_issues_parent_id` on (`parent_id`) for hierarchy and rollup traversal
* `ix_issues_sprint_id` on (`sprint_id`) for sprint membership
* `ix_issues_series_id` on (`series_id`)
* `uq_issues_series_occurrence` — unique on (`series_id`, `occurrence_on`) where `series_id` is not null
* `uq_issues_client_key` — unique on (`client_key`). Nulls do not collide, so a repeated create key returns the original issue and a create without a key still inserts ([One create per submit](../adr/one-create-per-submit.md))

### series

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `project_id` | INTEGER | not null, references `projects(id)` `ON DELETE CASCADE` |
| `title` | TEXT | not null |
| `description` | TEXT | not null, default `''` |
| `type` | TEXT | not null, `CHECK` in (`epic`, `story`, `subtask`) |
| `priority` | TEXT | not null, default `'p4'`, `CHECK` in (`p1`, `p2`, `p3`, `p4`, `p5`) |
| `state` | TEXT | not null, default `'active'`, `CHECK` in (`active`, `paused`, `stopped`) |
| `spawn_mode` | TEXT | not null, `CHECK` in (`calendar`, `after_closed`) |
| `sprint_basis` | TEXT | not null, `CHECK` in (`due_on`, `start_on`, `created_on`) |
| `look_ahead_n` | INTEGER | not null, default 1, `CHECK >= 1` |
| `start_offset_days` | INTEGER | nullable; days **before** `occurrence_on`. Null together with `start_minute_of_day` means copies have no start |
| `start_minute_of_day` | INTEGER | nullable, `CHECK` null with the offset, or both set with minute 0–1439 and offset `>= 0` |
| `due_offset_days` | INTEGER | nullable; days **after** `occurrence_on`. Null together with `due_minute_of_day` means copies have no due |
| `due_minute_of_day` | INTEGER | nullable, `CHECK` null with the offset, or both set with minute 0–1439 and offset `>= 0`. When both start and due are set, start (occurrence minus start offset) must not be after due (occurrence plus due offset) |
| `freq` | TEXT | not null, `CHECK` in (`daily`, `weekly`, `monthly`, `yearly`) |
| `interval` | INTEGER | not null, default 1, `CHECK >= 1` |
| `weekdays` | TEXT | not null, default `''` |
| `month_day` | INTEGER | nullable |
| `nth_week` | INTEGER | nullable |
| `month` | INTEGER | nullable |
| `starts_on` | DATE | not null |
| `ends_on` | DATE | nullable |
| `occurrence_count` | INTEGER | nullable, `CHECK` null or `>= 1` |
| `parent_id` | INTEGER | nullable, references `issues(id)` `ON DELETE SET NULL` |
| `assignee_id` | INTEGER | nullable, references `users(id)` `ON DELETE SET NULL` |
| `reporter_id` | INTEGER | nullable, references `users(id)` `ON DELETE SET NULL` |
| `created_at` | TIMESTAMP | not null |
| `updated_at` | TIMESTAMP | not null |

`series_skips` records deleted occurrence dates so calendar mode does not recreate that cycle ([ADR 021](../adr/repeating-work-scheduling-manager.md)).

### series_labels

| Column | Type | Constraints |
| --- | --- | --- |
| `series_id` | INTEGER | not null, references `series(id)` `ON DELETE CASCADE`, part of primary key |
| `label_id` | INTEGER | not null, references `labels(id)` `ON DELETE CASCADE`, part of primary key |

Index: `ix_series_labels_label_id` on (`label_id`). The catalog is the same global `labels` table as issues ([Series recipe labels](../adr/series-recipe-labels.md)). Deleting a series drops its links; unused catalog rows remain.

### dependencies

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `source_id` | INTEGER | not null, references `issues(id)` `ON DELETE CASCADE` |
| `target_id` | INTEGER | not null, references `issues(id)` `ON DELETE CASCADE` |
| `kind` | TEXT | not null, `CHECK` in (`blocks`, `relates_to`) |
| `created_at` | TIMESTAMP | not null |

Indexes and constraints:

* `uq_dependencies_edge` — unique on (`source_id`, `target_id`, `kind`), rejecting duplicates
* `ck_dependencies_not_self` — `CHECK` (`source_id` is not `target_id`)
* `ix_dependencies_target_kind` on (`target_id`, `kind`) for blocker counts

There is no project column: links may cross projects ([ADR 014](../adr/cross-project-dependencies.md)), and cascade reaches a row through either endpoint. Cycle prevention is not expressible as a constraint and is enforced before insert.

### comments

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `issue_id` | INTEGER | not null, references `issues(id)` `ON DELETE CASCADE` |
| `author_id` | INTEGER | nullable, references `users(id)` `ON DELETE RESTRICT` |
| `body` | TEXT | not null |
| `created_at` | TIMESTAMP | not null |

Index: `ix_comments_issue_created` on (`issue_id`, `created_at`).

### issue_history

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `issue_id` | INTEGER | not null, references `issues(id)` `ON DELETE CASCADE` |
| `actor_name` | TEXT | not null |
| `field` | TEXT | not null, `CHECK` in (`status`, `assignee`, `approver`, `sprint`, `estimate`, `remaining`, `time spent`, `story points`, `business value`, `due date`, `parent`, `type`, `title`, `description`, `definition of done`, `priority`, `impact`, `risk assessment`, `labels`, `location`, `planned value`, `earned value`, `actual cost`, `target release`) |
| `from_value` | TEXT | not null |
| `to_value` | TEXT | not null |
| `created_at` | TIMESTAMP | not null |

Index: `ix_issue_history_issue_created` on (`issue_id`, `created_at`). Who, from, and to are snapshotted labels so a later rename does not rewrite old lines ([ADR 025](../adr/ADR-025.md)).

### request_logs

One row per signed-in HTTP request ([Log tracker](../adr/log-tracker.md)). The path has no query string. Secrets, bodies, and query strings are not stored. `change_note` is a short label of what a successful write changed, or null.

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `user_id` | INTEGER | nullable, references `users(id)` `ON DELETE SET NULL` |
| `actor_name` | TEXT | not null |
| `method` | TEXT | not null |
| `path` | TEXT | not null |
| `status_code` | INTEGER | not null |
| `change_note` | TEXT | nullable |
| `created_at` | TIMESTAMP | not null |

Indexes: `ix_request_logs_created_id` on (`created_at`, `id`), `ix_request_logs_user_created` on (`user_id`, `created_at`). `actor_name` is a snapshot so a later rename does not rewrite old lines.

Substring search uses FTS5 trigram virtual tables, kept in step with the source rows by triggers ([Page JSON collections and index search text](../adr/paged-json-collections.md)): `issue_search` (title, description, definition of done, location, target release, issue key), `comment_search` (body, plus the issue id), `project_search`, `sprint_search`, `user_search`, and `request_log_search` (path). A needle shorter than three characters still uses `LIKE`.

### labels

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | INTEGER | primary key |
| `name` | TEXT | not null, unique, length 1–40 |
| `created_at` | TIMESTAMP | not null |

Names are stored lowercase. The catalog is global across projects ([ADR 031](../adr/ADR-031.md)).

### issue_labels

| Column | Type | Constraints |
| --- | --- | --- |
| `issue_id` | INTEGER | not null, references `issues(id)` `ON DELETE CASCADE`, part of primary key |
| `label_id` | INTEGER | not null, references `labels(id)` `ON DELETE CASCADE`, part of primary key |

Index: `ix_issue_labels_label_id` on (`label_id`). Deleting an issue drops its links; unused catalog rows remain.

## Derived, not stored

Three things the [domain model](../architecture/domain-model.md) describes have no table, by design.

**Board columns.** Generated by iterating the status enumeration in ordinal order ([ADR 013](../adr/planning-realization.md)).

**The backlog.** A project's issues where `sprint_id IS NULL` and `status` is not `done` or `cancelled`, ordered by `created_at` ascending. This is the amended definition from [ADR 013](../adr/planning-realization.md), which supersedes the rank-based definition in [ADR 005](../adr/boards-sprints-and-backlog.md).

**Effort, cost, and progress rollup.** Computed per request with a recursive query walking `parent_id` down from the issue, summing `estimate_minutes` and `spent_minutes` over the subtree, summing `remaining_minutes` excluding cancelled descendants, summing `planned_value_cents`, `earned_value_cents`, and `actual_cost_cents` over the subtree including cancelled descendants, counting descendants whose status is `done`, and counting descendants whose status is `cancelled` separately. Budget at completion, estimate at completion, and the two performance indexes are derived from those cost sums in the same pass ([Cost estimation](../adr/cost-estimation.md)). Nothing is cached or denormalized.

## Deletion behaviour

| Action | Result |
| --- | --- |
| Delete issue with children | Refused, `issue.has_children` |
| Delete childless issue | Cascades its comments, field history, label links, and every dependency naming it |
| Delete project | Cascades issues, sprints, board, note sections, pages, and note comments, and through issues their comments, field history, and dependency links, including links whose other end is in another project |
| Delete note section | Cascades its pages |
| Delete sprint | Its issues are unscheduled, not deleted |
| Delete user still referenced | Refused, `user.in_use` |

## Migrations

Alembic revisions live in `migrations/`. They were written by hand and reviewed against the models, because autogenerate does not reliably detect `CHECK` constraint changes, and SQLite column alterations use Alembic's batch operations. Migrations are applied only by `keel db upgrade`; `keel serve` verifies the revision and refuses to start when the database is behind ([ADR 007](../adr/sqlite-sqlalchemy-alembic.md)). The container entrypoint runs that same upgrade before serve ([Docker container](../adr/docker-container.md)).

| Revision | Adds |
| --- | --- |
| `0001` | `users` |
| `0002` | `projects`, `boards`, `issues` |
| `0003` | `issues.due_at` |
| `0004` | `sprints` and `issues.sprint_id` |
| `0005` | `dependencies` |
| `0006` | `comments` |
| `0007` | `projects.sprint_cadence` |
| `0008` | `cancelled` on `issues.status` |
| `0009` | `series`, `series_skips`, `issues.series_id` |
| `0010` | `issue_history` |
| `0011` | `title` and `description` on `issue_history.field` |
| `0012` | former series note on `issues` |
| `0013` | `issues.start_at` and series start/due offsets |
| `0014` | `issues.priority` and `priority` on `issue_history.field` |
| `0015` | `labels`, `issue_labels`, and `labels` on `issue_history.field` |
| `0016` | `issues.priority` server default `'p4'` |
| `0017` | `series.priority` |
| `0018` | `projects.sprint_ahead` |
| `0019` | series start offset stored as days before occurrence |
| `0020` | series start and due offsets nullable |
| `0021` | `series_labels` |
| `0022` | usernames, passwords, sessions, and API tokens |
| `0023` | email, first name, last name, and date of birth on `users` |
| `0024` | `request_logs` |
| `0025` | roles, permissions, and per-project grants |
| `0026` | `project_everyone_roles` |
| `0027` | `issues.definition_of_done` and `definition of done` on `issue_history.field` |
| `0028` | unique non-blank emails, and `password_reset_tokens` |
| `0029` | `issues.client_key` |
| `0030` | `issues.location` and `location` on `issue_history.field` |
| `0031` | `issues.planned_value_cents`, `issues.earned_value_cents`, `issues.actual_cost_cents`, and those names on `issue_history.field` |
| `0032` | `projects.currency` |
| `0038` | `issues.spent_minutes` and `time spent` on `issue_history.field` |
| `0039` | `issues.story_points` and `story points` on `issue_history.field` |
| `0044` | `projects.readme` |
| `0045` | `note_sections` and `note_pages` |
| `0046` | `note_comments` |
| `0047` | `issues.target_release` and `target release` on `issue_history.field` |
| `0048` | `issues.business_value` and `business value` on `issue_history.field` |
| `0049` | `issues.impact` and `impact` on `issue_history.field` |
| `0050` | `issues.approver_id` and `approver` on `issue_history.field` |
| `0051` | `issues.risk_assessment` and `risk assessment` on `issue_history.field` |
| `0052` | `user_widgets` |
| `0053` | inbox widget types, `home_widget_seeds`, and the default inbox widgets |

## Related documents

* [ADR 007: Persistence via SQLite, SQLAlchemy, and Alembic](../adr/sqlite-sqlalchemy-alembic.md)
* [ADR 012: Issue realization](../adr/issue-realization.md)
* [ADR 013: Planning realization](../adr/planning-realization.md)
* [ADR 014: Cross-project dependencies and cycle detection](../adr/cross-project-dependencies.md)
* [ADR 019: Auto-sprint cadence](../adr/auto-sprint-cadence.md)
* [Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)
* [ADR 020: Cancelled status](../adr/cancelled-status.md)
* [ADR 021: Repeating work via Scheduling Manager](../adr/repeating-work-scheduling-manager.md)
* [ADR 025: Lightweight per-issue field history](../adr/ADR-025.md)
* [ADR 030: Issue priority as a required ranked field](../adr/ADR-030.md)
* [ADR 031: Issue labels](../adr/ADR-031.md)
* [Series recipe priority](../adr/series-recipe-priority.md)
* [Series recipe labels](../adr/series-recipe-labels.md)
* [Domain model](../architecture/domain-model.md)
* [Data dictionary](../architecture/data-dictionary.md)
* [API reference](api.md)
* [Module layout](module-layout.md)
* [One create per submit](../adr/one-create-per-submit.md)
