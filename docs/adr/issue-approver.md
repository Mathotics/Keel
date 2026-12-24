# Issue approver

* **Status:** Accepted
* **Date:** 2026-12-24

## Background

An issue already names a reporter and an optional assignee. KEEL-220 asks for an Approver: a person stored on the issue. The story is explicit that this field only stores a user. It does not send the issue for approval, change status, or notify anyone.

## Problem Statement

Who is meant to approve the work lives in a comment or someone's memory. A reader cannot see that person on the issue. There is no field whose only job is to name the approver.

## Objective(s)

- Give every issue one optional approver, stored as a user.
- Leave it unset until someone sets it.
- Let the website and the phone app show it and change it.
- Keep the field inert: no approval workflow, no status change, and no notification.

## Scope and Deliverables

### In-Scope

* An `approver_id` on Issue, unset until set, referencing a user.
* An Approver fact on the issue page, directly after Assignee, editing in place.
* An Approver field on Create, in Planning, directly after Assignee.
* Create, read, and update through the JSON issue API.
* An `approver` line in the per-issue history ([ADR 025](ADR-025.md)).
* Read, create, and edit in the Android shell ([Android app shell](android-app-shell.md)), including the offline queue and conflict list.

### Out-of-Scope

* Sending the issue to the approver, waiting for a decision, or recording approve and reject.
* Changing status, assignee, or any other field when the approver is set.
* Notifying the approver.
* An Assign to me style shortcut.
* An approver on the series recipe, so spawned copies would inherit one.
* A board card, backlog column, calendar label, or filter for the field.

### Deliverables

* This ADR as the behavior source of truth.
* The Issue column, an Alembic revision, service and schema wiring, the issue-page fact, the Create field, and the `/web` route.
* Android shell parity.
* Updates to the data model, API reference, UI design, domain model, capabilities, use cases, glossary, and v1 scope.

## Technical Requirements

* **Must** store `approver_id` as a nullable foreign key to `users.id` with `ON DELETE RESTRICT`.
* **Must** leave existing issues unset, and **Must** leave a create that omits the field unset.
* **Must** refuse an id that does not name a user.
* **Must** treat a blank box as unset.
* **Must** place the fact directly after Assignee, and **Must** autosubmit it the same way the other facts do, with a Save button when JavaScript has not run.
* **Must** use the same people lookup as Assignee.
* **Must** accept `approver_id` on the issue create and patch bodies, and **Must** return it on every issue read. An absent PATCH key leaves the stored user alone. An explicit null clears it.
* **Must** record a history line under the field name `approver` when the stored user changes, using the display name and *none* for an unset side. **Must Not** record a line when the save is a no-op.
* **Must** widen the `issue_history.field` `CHECK` constraint to allow that name. The name fits the column's 20-character limit.
* **Must** refuse deleting a user who is still named as an approver, the same way a reporter or assignee is protected.
* **Must Not** notify anyone, change status, or start an approval when the approver is set.
* **Must Not** require the field, and **Must Not** add it to the series recipe in this change.
* Changing the approver **Must** require Edit issues, the same gate as the other content fields.

## Consequences

* **Good:** The intended approver has a stable home next to the assignee, without inventing a workflow.
* **Good:** Existing issues stay valid. The field arrives unset and nothing else on the issue changes.
* **Bad:** The issue page and Create grow one more people box that most issues will leave blank.
* **Bad:** A repeating job has to restate its approver on every copy until the recipe gains the field.
* **Risk:** Readers will expect the named person to be asked to approve. Accepted: this change only stores the user.

## System Design

### Technical Stack and Architecture

The Issue ORM column, the `IssueCreate` / `IssueUpdate` / `IssueRead` schemas, `create_issue` and `update_issue`, the JSON routes, and the `/web` forms carry one more nullable user id. `update_issue` records history with `approver_label`, which reads *none* when unset. The issue page gains one fact and one `POST /web/issues/{issue_id}/approver` route. The phone stores the id on the local issue, shows the display name under Assignee, and sends it only when it differs from what is already stored. Setting the approver does not call the notification service.

### UML Diagrams

```mermaid
classDiagram
  class Issue {
    title String
    assignee_id Integer
    approver_id Integer
  }
  class User {
    display_name String
  }
  class IssueHistory {
    field String
    from_value Text
    to_value Text
  }
  Issue --> User : approver
  Issue --> IssueHistory : one line per changed field
  note for Issue "approver_id stores a user and does nothing else"
```

```mermaid
flowchart TD
  page[Issue page] --> assignee[Assignee]
  assignee --> approver[Approver]
  approver --> lookup[People lookup, empty until set]
  lookup --> post["POST /web/issues/id/approver"]
  post --> service[update_issue stores the user]
  service --> changed{Different from stored?}
  changed -->|yes| line[History line: approver]
  changed -->|no| quiet[No history line]
  service --> inert[No notification and no status change]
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
