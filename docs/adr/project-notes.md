# Project notes

* **Status:** Accepted
* **Date:** 2026-12-14
* **Amended:** 2026-12-18. A page has its own comments. Writing a comment does not change the page. A section can be folded, and that choice stays in this browser. The section list and each section's pages use the same page controls as the tables.

## Background

A project homepage now shows a README ([Project README homepage](project-readme.md)). That README is one document. KEEL-120 asks for a notes page in the style of Confluence or OneNote: sections that hold pages, each page edited with the shared Markdown editor. The project page already has Board, Backlog, Sprints, Schedules, New issue, and Access. Notes open from a button in that same row, on the website and on the phone.

Issue descriptions already render as Markdown through the shared Write / Preview editor ([ADR 017](markdown-descriptions-and-comments.md), [Markdown editor behavior](markdown-editor-behavior.md)).

## Problem Statement

A project can introduce itself on the homepage, but it has nowhere to keep a set of working notes. Putting those notes in the README would turn the introduction into a pile of pages. Putting them on issues would tie a note to a ticket that may not exist.

## Objective(s)

- Give every project a notes page of sections and pages.
- Edit a page with the same Markdown editor used on issues and the README.
- Open notes from the project action row on the website and the phone.
- Keep the JSON API and Find on the same notes.

## Scope and Deliverables

### In-Scope

* Note sections and note pages stored per project.
* `/projects/{key}/notes`, opened from a Notes button beside the other project actions.
* The shared Markdown editor on a page for a person who can edit notes.
* Create, read, update, and delete through the JSON API.
* Find matches on a page title, a page body, or a section title.
* The phone notes screen, opened from the project homepage.

### Out-of-Scope

* Changing the homepage README, the short description, or Project settings.
* Nested pages, attachments, or a page history.
* Reordering sections or pages after they are created. New items are added at the end.
* A separate global permission. Editing notes is a project permission.

### Deliverables

* This record.
* The tables, an Alembic revision, service and schema wiring, the notes page, and the web form posts.
* Phone notes parity.
* Updates to the data model, API reference, UI design, RBAC catalog, and the architecture notes this change moves.

## Technical Requirements

* **Must** store a section with a project, a title, and a position, and a page with a section, a title, a Markdown body, and a position.
* **Must** keep titles and bodies stripped, and **Must** refuse a blank title.
* **Must** add a new section or page after the ones already there.
* **Must** delete a section's pages when the section is deleted, and **Must** delete a project's notes when the project is deleted.
* **Must** show Notes on the project homepage beside Board, Backlog, Sprints, Schedules, New issue, and Access, for a person who can view notes.
* **Must** let a person fold a section so its pages are hidden while the title stays. The choice is a `keel_notes_folded` cookie on this browser. Hide and Show post that cookie when JavaScript has not run. Folding a section does not change the notes.
* **Must** page the section list and the pages inside a section with the same items-per-page, first, previous, next, and last controls as the tables. Turning one list's page leaves the others, and the open page, where they were.
* **Must** render a page as Markdown with the same sanitizer as issue descriptions.
* **Must** let a person with Edit notes change sections and pages with the shared Write / Preview editor.
* **Must** show the rendered page to a person who can view notes and cannot edit them.
* **Must** show that page's comments under the page, and **Must** let a person with Comment on notes add one without changing the page. Comment on notes requires View notes and the global Create comments permission. The author may remove their own comment. Delete any comment still removes a comment written by someone else.
* **Must** require View notes to read notes, and Edit notes to change them. View notes requires View issues. Edit notes requires View notes. Viewer holds View notes. Contributor holds Edit notes.
* **Must** expose the section tree and the page writes on the JSON API.
* **Must** search note pages in Find and open the matching page.
* **Must** open a phone notes screen from the project homepage and save through the same JSON API.
* **Must Not** store notes in the project README or the short description.

## Consequences

* **Good:** A project can keep working notes without turning the homepage into a wiki.
* **Good:** The same Markdown editor is used for a note page, an issue, and the README.
* **Bad:** Sections and pages stay in creation order. Moving them is a later change.
* **Risk:** Find now matches note text. Accepted; a note is project text a reader should be able to find.

## System Design

### Technical Stack and Architecture

`note_sections` belongs to a project. `note_pages` belongs to a section. The notes service owns create, rename, save, and delete. The website page lists the tree and posts forms under `/web`. The JSON API returns the tree and accepts the same writes. Find searches page title, page body, and section title with the same substring match used for short queries. The phone reads the tree and patches a page.

View notes and Edit notes are project permissions. The catalog seeds them on startup. Viewer can read. Contributor can edit.

### UML Diagrams

```mermaid
flowchart LR
  home["/projects/{key}"] --> notes["/projects/{key}/notes"]
  notes --> section["Section"]
  section --> page["Page Markdown"]
  api["JSON notes API"] --> page
```

## Supporting Documentation

* [Project README homepage](project-readme.md)
* [ADR 017: Render issue descriptions and comments as Markdown](markdown-descriptions-and-comments.md)
* [UI design](../design/ui.md)
* [API reference](../design/api.md)
* [Data model](../design/data-model.md)
* [RBAC catalog](../design/rbac-catalog.md)
