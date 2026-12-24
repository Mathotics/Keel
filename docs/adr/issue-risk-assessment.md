# Issue risk assessment

* **Status:** Accepted
* **Date:** 2026-12-24

## Background

An issue already records urgency (`priority`) and severity (`impact`). KEEL-221 asks for Risk assessment, so a reader can say how likely the work is to go wrong without overloading Impact or Priority.

Priority is how soon the work should move. Impact is how bad it is if the work is wrong, late, or left undone. Risk assessment is how likely that bad outcome is. The three facts can disagree: a Critical impact can still be Low risk, and a High risk can wait until next sprint.

## Problem Statement

The risk of an issue lives in the title, a comment, or someone's memory. A reader cannot scan for it, and a later edit of the description can bury it. There is no field whose only job is risk.

## Objective(s)

- Give every issue one optional risk assessment from a fixed four-level scale.
- Leave it unset until someone sets it.
- Let the website and the phone app show it and change it.

## Scope and Deliverables

### In-Scope

* A `risk_assessment` attribute on Issue, unset until set.
* Four values: Critical, High, Medium, Low.
* A Risk assessment fact on the issue page, directly after Impact, editing in place.
* A Risk assessment field on Create, in Planning, directly after Impact.
* Create, read, and update through the JSON issue API.
* A `risk assessment` line in the per-issue history ([ADR 025](ADR-025.md)).
* Read, create, and edit in the Android shell ([Android app shell](android-app-shell.md)), including the offline queue and conflict list.

### Out-of-Scope

* Making it required, or defaulting new issues to a rank.
* Showing risk on board cards, backlog rows, or issue tables.
* Filtering or sorting by risk.
* A risk assessment on the series recipe, so spawned copies would inherit one.
* Searching the value in Find.

### Deliverables

* This ADR as the behavior source of truth.
* Domain enumeration, schema column, Alembic revision, API and page wiring.
* Android shell parity.
* Updates to the data model, API reference, UI design, domain model, capabilities, use cases, glossary, and v1 scope.

## Technical Requirements

* **Must** store risk assessment as a nullable lowercase string guarded by a `CHECK` constraint, matching type, status, priority, and impact.
* **Must** use the values `critical`, `high`, `medium`, `low` on the wire and in storage, in that rank order (highest first).
* **Must** label them *Critical*, *High*, *Medium*, and *Low*.
* **Must** leave existing issues unset, and **Must** leave a create that omits the field unset.
* **Must** treat a blank box as unset.
* **Must** place the fact directly after Impact, and **Must** autosubmit it the same way the other facts do, with a Save button when JavaScript has not run.
* **Must** accept `risk_assessment` on the issue create and patch bodies, and **Must** return it on every issue read. An absent PATCH key leaves the stored value alone. An explicit null clears it.
* **Must** record a history line under the field name `risk assessment` when the value changes, using the same labels the page shows and *none* for an unset side. **Must Not** record a line when the save is a no-op.
* **Must** widen the `issue_history.field` `CHECK` constraint to allow that name. The name fits the column's 20-character limit.
* **Must Not** require the field, and **Must Not** add it to the series recipe in this change.

## Consequences

* **Good:** Likelihood has a stable home next to severity, and a later reader can see the rank without opening the description.
* **Good:** Existing issues stay valid. The field arrives unset and nothing else on the issue changes.
* **Bad:** The issue page and Create grow one more menu that most issues will leave blank.
* **Bad:** A repeating job has to restate its risk on every copy until the recipe gains the field.
* **Risk:** People will treat Risk assessment as a second Impact. Accepted: the two scales stay separate, and Impact remains the severity rank.

## System Design

### Technical Stack and Architecture

`IssueRiskAssessment` lives in `keel.domain.enums` next to impact. The ORM column, Pydantic schemas, issue service, JSON routes, and `/web` forms pass that enumeration through, with null meaning unset. `update_issue` records history with `risk_assessment_label`. The issue page gains one fact and one `POST /web/issues/{issue_id}/risk-assessment` route. The phone stores the value on the local issue, shows it under Impact, and sends it only when it differs from what is already stored.

### UML Diagrams

```mermaid
classDiagram
  class Issue {
    title String
    impact IssueImpact
    risk_assessment IssueRiskAssessment
  }
  class IssueHistory {
    field String
    from_value Text
    to_value Text
  }
  Issue --> IssueHistory : one line per changed field
  note for Issue "risk assessment is Critical, High, Medium, or Low, unset until set"
```

```mermaid
flowchart TD
  page[Issue page] --> impact[Impact]
  impact --> risk[Risk assessment]
  risk --> menu[None, Critical, High, Medium, Low]
  menu --> post["POST /web/issues/id/risk-assessment"]
  post --> service[update_issue stores the value]
  service --> changed{Different from stored?}
  changed -->|yes| line[History line: risk assessment]
  changed -->|no| quiet[No history line]
```

## Supporting Documentation

* [ADR 025: Lightweight per-issue field history](ADR-025.md)
* [Issue impact](issue-impact.md)
* [Android app shell](android-app-shell.md)
* [Data model](../design/data-model.md)
* [API reference](../design/api.md)
* [UI design](../design/ui.md)
* [Domain model](../architecture/domain-model.md)
* [Capabilities](../architecture/capabilities.md)
* [Use cases](../architecture/use-cases.md)
* [Glossary](../architecture/glossary.md)
