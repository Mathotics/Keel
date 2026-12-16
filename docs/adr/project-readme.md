# Project README homepage

* **Status:** Accepted
* **Date:** 2026-12-14

## Background

A project already has a short `description`, shown on the project list and edited in Project settings. The project page at `/projects/{key}` listed every issue in a paged table. KEEL-121 asks for a README-styled homepage: a Markdown body separate from that short description, shown where the issue table used to be.

Issue descriptions already render as Markdown through the shared Write / Preview editor ([ADR 017](markdown-descriptions-and-comments.md), [Markdown editor behavior](markdown-editor-behavior.md)). ADR 017 left project descriptions as plain text.

## Problem Statement

The project page was an issue directory. A reader who opened the project could not see a written introduction, and the short description was a one-line settings field. Putting that introduction in the description would mix a list blurb with a homepage document.

## Objective(s)

- Give every project a README body, stored apart from the short description.
- Show that README on the project homepage in place of the issue table.
- Edit it with the same Markdown editor used on issues.
- Keep the JSON API, Find, and the phone app on the same field.

## Scope and Deliverables

### In-Scope

* A `readme` text attribute on Project, default empty, never null.
* The project homepage at `/projects/{key}`: status counts, the existing action buttons, the README, then Project settings and delete.
* The shared Markdown editor on that README for a person who can change project settings.
* Create, read, and update through the JSON project API.
* Find matches on the README text.
* The phone project homepage, opened from the project list.

### Out-of-Scope

* Changing the short description, the project list, or Project settings.
* A notes wiki. That is [Project notes](project-notes.md).
* Markdown in the short description.
* Putting the issue table back on the homepage. Issues stay on Board, Backlog, and the other project pages.

### Deliverables

* This record.
* The Project column, an Alembic revision, service and schema wiring, the homepage panel, and `POST /web/projects/{project_id}/readme`.
* Phone homepage parity.
* Updates to the data model, API reference, UI design, and the architecture notes this change moves.

## Technical Requirements

* **Must** store `readme` as `TEXT`, not null, defaulting to the empty string, and **Must** backfill existing projects to empty.
* **Must** strip leading and trailing whitespace on create and update, matching Description.
* **Must** keep `description` as the short plain-text blurb. The README **Must Not** replace it.
* **Must** show the README on `/projects/{key}` in place of the issue table and its pager.
* **Must** keep the status counts and the Board, Backlog, Sprints, Schedules, New issue, and Access actions on that page.
* **Must** render the README as Markdown with the same sanitizer as issue descriptions.
* **Must** let a person with Change project settings edit the README with the shared Write / Preview editor, resting on the rendered text until they click it.
* **Must** show the rendered README, or “No README yet.”, to a person who can open the project and cannot change its settings.
* **Must** accept `readme` on project create and patch, and **Must** return it on every project read. An absent PATCH key leaves the stored text alone.
* **Must** search the README in Find, and **Must** use a README snippet when the key, name, and description do not match.
* **Must** open a phone project homepage from the project list, show the README there, and save it through the same JSON field.
* **Must Not** list the project's issues on that homepage.

## Consequences

* **Good:** Opening a project shows a written homepage, and the short description stays a list blurb.
* **Good:** The existing Markdown editor and sanitizer carry the field, so the homepage does not invent a second editor.
* **Bad:** The homepage no longer lists issues. Board and Backlog are the lists.
* **Risk:** Find now matches README text that used to be invisible to it. Accepted; it is the same contract the short description already has.

## System Design

### Technical Stack and Architecture

The Project ORM column, `ProjectCreate` / `ProjectUpdate` / `ProjectRead`, `create_project` and `update_project`, and the JSON routes carry one more string. The homepage template drops the issue table and pager, and includes `_markdown_field.html` for the README. `POST /web/projects/{project_id}/readme` saves that field and returns to the homepage. Find adds the README to the project match and snippet fallback. The project search index includes the new column. The phone project list opens a homepage that reads and patches the same JSON field.

### UML Diagrams

```mermaid
flowchart LR
  list["/projects"] --> home["/projects/{key}"]
  home --> readme["README Markdown"]
  home --> board["Board / Backlog / Sprints"]
  api["PATCH /api/v1/projects/{id}"] --> readme
  phone["Phone project homepage"] --> api
```

## Supporting Documentation

* [ADR 017](markdown-descriptions-and-comments.md)
* [Markdown editor behavior](markdown-editor-behavior.md)
* [UI design](../design/ui.md)
* [API reference](../design/api.md)
* [Data model](../design/data-model.md)
