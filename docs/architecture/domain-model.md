# Domain model

A conceptual entity–relationship model for Keel v1. It names the domain entities, their meaningful attributes in domain terms, and how they relate. It is deliberately **conceptual**: no tables, columns, data types, keys, or indexes. The physical realization is documented separately in the [data model](../design/data-model.md).

Terms are defined in the [glossary](glossary.md). How each term relates to the others, and how it behaves, is in the [data dictionary](data-dictionary.md). The modeling decisions behind this diagram are recorded in [ADR 003](../adr/unified-issue-model.md), [ADR 004](../adr/shared-fixed-workflow.md), [ADR 005](../adr/boards-sprints-and-backlog.md), and [ADR 006](../adr/ticket-dependencies.md). Their implementation-level realization is recorded in [ADR 012](../adr/issue-realization.md), [ADR 013](../adr/planning-realization.md), [ADR 014](../adr/cross-project-dependencies.md), and [ADR 030](../adr/ADR-030.md).

## Entity–relationship diagram

```mermaid
erDiagram
  USER ||--o{ ISSUE : "reports"
  USER ||--o{ ISSUE : "is assigned"
  USER ||--o{ COMMENT : "authors"

  PROJECT ||--o{ ISSUE : "contains"
  PROJECT ||--o{ BOARD : "has"
  PROJECT ||--o{ SPRINT : "has"
  PROJECT ||--o{ SERIES : "schedules"
  SERIES ||--o{ ISSUE : "spawns"

  ISSUE ||--o{ ISSUE : "parent of"
  SPRINT ||--o{ ISSUE : "schedules"
  STATUS ||--o{ ISSUE : "classifies"
  ISSUE ||--o{ COMMENT : "carries"
  ISSUE ||--o{ ISSUE_HISTORY : "records"
  ISSUE ||--o{ ISSUE_LABEL : "tagged by"
  LABEL ||--o{ ISSUE_LABEL : "names"

  BOARD ||--o{ BOARD_COLUMN : "orders"
  STATUS ||--o{ BOARD_COLUMN : "surfaced by"

  ISSUE ||--o{ DEPENDENCY : "is source of"
  ISSUE ||--o{ DEPENDENCY : "is target of"
```

## Entities

Each entity lists its attributes in domain terms only.

### User
The owner or a collaborator. There are no roles. Each person signs in with a username and password ([Password login](../adr/password-login.md)).
* Display name. Optional first name, last name, email address, and date of birth, edited on the person's own profile ([User profile](../design/user-profile.md)).
* Relationships: reports many issues; is assigned many issues; authors many comments.

### Project
A first-class container that scopes a body of work. Multiple projects coexist.
* Name; short description; README homepage body, stored as Markdown source and separate from the description ([Project README homepage](../adr/project-readme.md)).
* Key — a short identifier that prefixes the project's issue numbers (see [ADR 012](../adr/issue-realization.md)).
* Sprint cadence — off, or a rhythm that automatically opens and closes sprints, optionally keeping upcoming windows planned (see [ADR 019](../adr/auto-sprint-cadence.md), [Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)).
* Relationships: contains many issues; has many boards; has many sprints; has many repeating series; has many note sections, and each section holds note pages ([Project notes](../adr/project-notes.md)). Its **backlog** is not a separate entity — it is a derived view over the project's issues (see Backlog below).

### Issue
The single work entity. Its **type** distinguishes an Epic, a Story, or a Subtask; the parent relationship forms the Epic → Story → Subtask hierarchy. Modeled as one entity per [ADR 003](../adr/unified-issue-model.md).
* Title; description; definition of done — the criteria that have to be true before the issue may move to *Done*, optional and unvalidated ([Issue definition of done](../adr/issue-definition-of-done.md)).
* Type — one of *Epic*, *Story*, *Subtask*.
* Priority — one of *P1 — Highest*, *P2 — Critical*, *P3 — Major*, *P4 — Minor*, *P5 — Trivial*; every issue has one, defaulting to *P4 — Minor* ([ADR 030](../adr/ADR-030.md)).
* Optional impact — one of *Critical*, *High*, *Medium*, *Low*, unset until someone sets it ([Issue impact](../adr/issue-impact.md)).
* Optional risk assessment — one of *Critical*, *High*, *Medium*, *Low*, unset until someone sets it ([Issue risk assessment](../adr/issue-risk-assessment.md)).
* Optional approver — a user named on the issue, unset until someone sets it. The field stores the person and does not start an approval ([Issue approver](../adr/issue-approver.md)).
* Number — a per-project sequence which, with the project's key, names the issue (see [ADR 012](../adr/issue-realization.md)).
* Status — one of the shared workflow statuses (see Status).
* Optional start date/time; optional due date/time — when both are set, start must not be after due (see [ADR 029](../adr/ADR-029.md)).
* Optional location — where the work will happen, blank until set, at most 300 characters ([Issue location](../adr/issue-location.md)).
* Optional target release — the release the work is aimed at, blank until set, at most 300 characters ([Issue target release](../adr/issue-target-release.md)).
* Estimated time; time spent; time remaining — time-based effort tracking for the issue.
* Story points — a whole-number size on the issue, unset until someone sets it.
* Business value — a whole-number worth on the issue, unset until someone sets it ([Issue business value](../adr/issue-business-value.md)).
* Relationships: belongs to one project; optionally has one parent issue and many child issues; optionally scheduled in one sprint; optionally belongs to one repeating series as an occurrence; classified by one status; reported by one user; optionally assigned to one user; optionally names one approver; tagged by many labels; carries many comments; records many history lines; participates in many dependencies as source and as target.

### Label
A reusable free-form tag on an issue ([ADR 031](../adr/ADR-031.md)). The catalog is global, not per-project.
* Name — lowercase, unique.
* Relationships: tags many issues.

### Status
A state in the shared, fixed workflow. The status set is shared across all projects and is not user-configurable in v1 — see [ADR 004](../adr/shared-fixed-workflow.md). The concrete set is *To Do*, *In Progress*, *In Review*, *Blocked*, *Done*, and *Cancelled*. *Done* and *Cancelled* are closed; only *Done* is completed ([ADR 020](../adr/cancelled-status.md)). Because the set is fixed, it is realized as an enumeration in code rather than as stored records (see [ADR 013](../adr/planning-realization.md)).
* Name; ordinal position in the workflow.
* Relationships: classifies many issues; surfaced by many board columns.

### Board
A Kanban view that presents issues as cards arranged by status. A board is a **view** over the issue pool, not a container that owns issues (see [ADR 005](../adr/boards-sprints-and-backlog.md)). Each project has one stored board row; `/board` is an additional master view across all projects ([ADR 032](../adr/ADR-032.md)).
* Name.
* Relationships: belongs to one project; orders many board columns. The master view belongs to no project.

### Board column
A vertical lane on a board that surfaces the issues currently in one status.
* Order on the board.
* Relationships: belongs to one board; surfaces one status.

### Sprint
A time-boxed set of scheduled issues within a project. Sprint membership is an attribute of the issue, not a separate copy of it (see [ADR 005](../adr/boards-sprints-and-backlog.md)).
* Name; goal.
* State — one of *planned*, *active*, *completed*.
* Start date; end date.
* Relationships: belongs to one project; schedules many issues.

### Series
A repeating recipe that spawns ordinary issues. Recurrence is not an issue type ([ADR 021](../adr/repeating-work-scheduling-manager.md)).
* Title; default description; type; priority; assignee; optional parent.
* Cadence (daily / weekly / monthly / yearly, with interval and optional end).
* Spawn mode — on the calendar, or after the previous copy is closed.
* Sprint assignment basis — creation date, due date, or start date; look-ahead N when no sprint overlaps.
* Optional start and due for each copy — start is days before the occurrence plus clock time; due is days after plus clock time. Either or both may be omitted ([ADR 029](../adr/ADR-029.md)).
* State — *active* or *paused*. Delete removes the recipe; leftover *stopped* series are treated as deleted ([ADR 028](../adr/ADR-028.md)).
* Relationships: belongs to one project; spawns many issue occurrences.

### Dependency
A directed, typed link between two issues. A *blocks* link asserts an ordering constraint; a *relates-to* link is a non-blocking association. *Blocks* links must not form a cycle (see [ADR 006](../adr/ticket-dependencies.md)).
* Kind — one of *blocks*, *relates-to*.
* Relationships: has one source issue and one target issue.

### Comment
A note attached to an issue, capturing discussion and context over time.
* Body; time written.
* Relationships: belongs to one issue; authored by one user.

### Issue history
A reconstructive changelog of field changes on one issue ([ADR 025](../adr/ADR-025.md)). Not a product-wide audit log.
* Who; when; field; previous value; new value.
* Relationships: belongs to one issue.

## Backlog (a view, not an entity)

The backlog is the list of a project's issues that have **no sprint assigned** and are **not closed**, ordered by when they were created, oldest first. It is derived from Issue attributes rather than stored as its own entity. This keeps a single source of truth for every issue regardless of whether it is being viewed on the board, in a sprint, or in the backlog — see [ADR 005](../adr/boards-sprints-and-backlog.md).

[ADR 013](../adr/planning-realization.md) amends [ADR 005](../adr/boards-sprints-and-backlog.md) here: the backlog carries no manual rank, and membership is defined by having no sprint at all rather than by not being in an *active* sprint, so pulling an issue into a planned sprint removes it from the backlog immediately.

## Persistence

Every entity above must be **durably stored** so that projects, issues, sprints, boards, comments, issue history, labels, and dependencies survive restarts. **How** persistence is realized was deliberately left open at the system level and is now decided in [ADR 007](../adr/sqlite-sqlalchemy-alembic.md), with the concrete schema in the [data model](../design/data-model.md). This document specifies *that* entities persist, not *how*.

## Related documents

* [Context](context.md)
* [Use cases](use-cases.md)
* [Capabilities](capabilities.md)
* [v1 scope](v1-scope.md)
* [Glossary](glossary.md)
* [Data dictionary](data-dictionary.md)
* [Data model (physical schema)](../design/data-model.md)
