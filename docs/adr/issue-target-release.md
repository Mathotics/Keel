# Issue target release

* **Status:** Accepted
* **Date:** 2026-12-24

## Background

An issue already records when work happens (`start_at`, `due_at`), where it happens (`location`), and what it is (title, description, definition of done). KEEL-217 asks for which software release the work is aimed at, so a developer can trace Target Releases with the rest of the issue.

Sprints time-box the work. A release name is a different fact: several sprints can feed one release, and a release can be named before any sprint exists.

## Problem Statement

The intended release lives in the title, a label, or someone's memory. A reader cannot scan for it, and a later edit of the description can bury it. There is no field whose only job is the target release.

## Objective(s)

- Give every issue one optional target release name.
- Leave it blank until someone sets it.
- Let the website and the phone app show it and change it, and let Find reach it.

## Scope and Deliverables

### In-Scope

* A `target_release` string on Issue, default empty, never null, at most 300 characters.
* A Target Release fact on the issue page, directly after Location, editing in place.
* A Target Release field on Create, in Dates and effort, directly after Location.
* Create, read, and update through the JSON issue API.
* A `target release` line in the per-issue history ([ADR 025](ADR-025.md)).
* Find matches on the text, with a snippet only when the key, title, description, definition of done, and location do not already explain the hit ([ADR 016](find-from-the-top-bar.md)).
* Read, create, and edit in the Android shell ([Android app shell](android-app-shell.md)), including the offline queue and conflict list.

### Out-of-Scope

* Making it required, or checking that the text names a real release.
* A catalog of releases, a release entity, or a version picker.
* A target release on the series recipe, so spawned copies would inherit one.
* A board card, backlog column, calendar label, or filter for the field.
* Markdown rendering. The text is shown as typed.

### Deliverables

* This ADR as the behavior source of truth.
* The Issue column, an Alembic revision, service and schema wiring, the issue-page fact, the Create field, and the `/web` route.
* Android shell parity.
* Updates to the data model, API reference, UI design, domain model, capabilities, use cases, glossary, and v1 scope.

## Technical Requirements

* **Must** store `target_release` as a string of at most 300 characters, not null, defaulting to the empty string, and **Must** backfill existing issues to empty.
* **Must** strip leading and trailing whitespace on create and update, and **Must** keep at most 300 characters after that strip.
* **Must** treat empty as "not set": the issue page shows an empty box with the placeholder *Which release is this for?*, and the phone's read-only line says *None*.
* **Must** place the fact directly after Location and before Estimate, spanning the facts row, and **Must** autosubmit it the same way the other facts do, with a Save button when JavaScript has not run.
* **Must** accept `target_release` on the issue create and patch bodies, and **Must** return it on every issue read. An absent PATCH key leaves the stored text alone. A create that omits it stores empty.
* **Must** record a history line under the field name `target release` when the trimmed text changes, using the same *none* placeholder as Description for an empty side. **Must Not** record a line when the save is a no-op.
* **Must** widen the `issue_history.field` `CHECK` constraint to allow that name. The name fits the column's 20-character limit.
* **Must** quote the text in the request-log note, the same as a title change, because a release name is short.
* **Must** search the text in Find. A snippet comes from description first, then definition of done, then location, then target release, then comments.
* **Must Not** require the field, and **Must Not** add it to the series recipe in this change.

## Consequences

* **Good:** A release name has a stable home next to the place, and Find can reach an issue by the release it is aimed at.
* **Good:** Existing issues stay valid. The field arrives empty and nothing else on the issue changes.
* **Bad:** The issue page and Create grow one more box that most issues will leave blank.
* **Bad:** A repeating job has to restate its release on every copy until the recipe gains the field.
* **Risk:** People will write version numbers, marketing names, and dates into the same box. Accepted: it is one free string, not a structured release.

## System Design

### Technical Stack and Architecture

No new machinery. The Issue ORM column, the `IssueCreate` / `IssueUpdate` / `IssueRead` schemas, `create_issue` and `update_issue`, the JSON routes, and the `/web` forms carry one more string. `update_issue` reuses `history_service.text_label`, so an empty side reads *none*. The issue page gains one fact and one `POST /web/issues/{issue_id}/target-release` route. Find adds one `ilike` and one snippet fallback after location. The FTS issue index gains the same column. The phone stores the string on the local issue, shows it under Location, and sends it only when it differs from what is already stored.

### UML Diagrams

```mermaid
classDiagram
  class Issue {
    title String
    location String
    target_release String
  }
  class IssueHistory {
    field String
    from_value Text
    to_value Text
  }
  Issue --> IssueHistory : one line per changed field
  note for Issue "target_release is plain text, at most 300 characters, empty until set"
```

```mermaid
flowchart TD
  page[Issue page] --> place[Location]
  place --> release[Target Release]
  release --> effort[Estimate]
  release --> box[Text box, empty until set]
  box --> post["POST /web/issues/id/target-release"]
  post --> service[update_issue trims the text]
  service --> changed{Different from stored?}
  changed -->|yes| line[History line: target release]
  changed -->|no| quiet[No history line]
```

## Supporting Documentation

* [ADR 025: Lightweight per-issue field history](ADR-025.md)
* [ADR 016: Find from the top bar by name](find-from-the-top-bar.md)
* [Issue location](issue-location.md)
* [Android app shell](android-app-shell.md)
* [Data model](../design/data-model.md)
* [API reference](../design/api.md)
* [UI design](../design/ui.md)
* [Domain model](../architecture/domain-model.md)
* [Capabilities](../architecture/capabilities.md)
* [Use cases](../architecture/use-cases.md)
* [Glossary](../architecture/glossary.md)
