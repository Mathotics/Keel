# Issue business value

* **Status:** Accepted
* **Date:** 2026-12-24

## Background

An issue already records size (`story_points`) and cost (`planned_value_cents`, `earned_value_cents`, `actual_cost_cents`). KEEL-218 asks for the business value of the work, so a reader can see what the issue is worth without hunting through the description.

Story points measure effort. Cost measures money spent. Business value is a separate score: how much the outcome is worth, independent of how large or expensive the work is.

## Problem Statement

The worth of an issue lives in the title, a comment, or someone's memory. A reader cannot scan for it, and a later edit of the description can bury it. There is no field whose only job is business value.

## Objective(s)

- Give every issue one optional business-value score.
- Leave it unset until someone sets it.
- Let the website and the phone app show it and change it.

## Scope and Deliverables

### In-Scope

* A `business_value` whole number on Issue, unset until set, never negative.
* A Business value fact on the issue page, directly after Story points, editing in place.
* A Business value field on Create, in Planning, directly after Story points.
* Create, read, and update through the JSON issue API.
* A `business value` line in the per-issue history ([ADR 025](ADR-025.md)).
* Read, create, and edit in the Android shell ([Android app shell](android-app-shell.md)), including the offline queue and conflict list.

### Out-of-Scope

* Making it required, or checking that the number matches a scoring scale.
* Rolling the value up from descendants.
* Using the score to rank the backlog automatically.
* A business value on the series recipe, so spawned copies would inherit one.
* A board card, backlog column, calendar label, or filter for the field.
* Searching the number in Find.

### Deliverables

* This ADR as the behavior source of truth.
* The Issue column, an Alembic revision, service and schema wiring, the issue-page fact, the Create field, and the `/web` route.
* Android shell parity.
* Updates to the data model, API reference, UI design, domain model, capabilities, use cases, glossary, and v1 scope.

## Technical Requirements

* **Must** store `business_value` as a nullable whole number, and **Must** leave existing issues unset.
* **Must** treat a blank box as unset, and **Must** refuse a fraction or a negative number.
* **Must** keep unset different from zero.
* **Must** place the fact directly after Story points, and **Must** autosubmit it the same way the other facts do, with a Save button when JavaScript has not run.
* **Must** accept `business_value` on the issue create and patch bodies, and **Must** return it on every issue read. An absent PATCH key leaves the stored number alone. An explicit null clears it. A create that omits it stores unset.
* **Must** record a history line under the field name `business value` when the number changes, using *none* for an unset side. **Must Not** record a line when the save is a no-op.
* **Must** widen the `issue_history.field` `CHECK` constraint to allow that name. The name fits the column's 20-character limit.
* **Must Not** require the field, **Must Not** roll it up, and **Must Not** add it to the series recipe in this change.

## Consequences

* **Good:** Worth has a stable home next to size, and a later reader can see the score without opening the description.
* **Good:** Existing issues stay valid. The field arrives unset and nothing else on the issue changes.
* **Bad:** The issue page and Create grow one more box that most issues will leave blank.
* **Bad:** A repeating job has to restate its value on every copy until the recipe gains the field.
* **Risk:** People will write ranks, dollars, and Fibonacci scores into the same box. Accepted: it is one whole number, not a structured scale.

## System Design

### Technical Stack and Architecture

No new machinery. The Issue ORM column, the `IssueCreate` / `IssueUpdate` / `IssueRead` schemas, `create_issue` and `update_issue`, the JSON routes, and the `/web` forms carry one more nullable integer, following story points. `update_issue` reuses `history_service.points_label`, so an unset side reads *none*. The issue page gains one fact and one `POST /web/issues/{issue_id}/business-value` route. The phone stores the number on the local issue, shows it under Story points, and sends it only when it differs from what is already stored.

### UML Diagrams

```mermaid
classDiagram
  class Issue {
    title String
    story_points Integer
    business_value Integer
  }
  class IssueHistory {
    field String
    from_value Text
    to_value Text
  }
  Issue --> IssueHistory : one line per changed field
  note for Issue "business_value is a whole number, unset until set, never negative"
```

```mermaid
flowchart TD
  page[Issue page] --> points[Story points]
  points --> value[Business value]
  value --> box[Whole-number box, empty until set]
  box --> post["POST /web/issues/id/business-value"]
  post --> service[update_issue stores the number]
  service --> changed{Different from stored?}
  changed -->|yes| line[History line: business value]
  changed -->|no| quiet[No history line]
```

## Supporting Documentation

* [ADR 025: Lightweight per-issue field history](ADR-025.md)
* [Android app shell](android-app-shell.md)
* [Data model](../design/data-model.md)
* [API reference](../design/api.md)
* [UI design](../design/ui.md)
* [Domain model](../architecture/domain-model.md)
* [Capabilities](../architecture/capabilities.md)
* [Use cases](../architecture/use-cases.md)
* [Glossary](../architecture/glossary.md)
