# Home page widgets

* **Status:** Accepted
* **Date:** 2026-12-28

## Background

`/` is the acting user's personal inbox ([ADR 022](personal-work-inbox.md)). This browser can fold, remove, and reorder those inbox panels, and that layout stays in cookies ([Customizable home panels](customizable-home-panels.md)). KEEL-52 asks for a different kind of customization: saved dashboard widgets whose configuration follows the signed-in person. The first widget type is a SQL Query Table. KEEL-53 already accepts one read-only SQL command and returns the rows the caller may see ([SQL Query Interface](sql-query-interface.md)). The query page uses that same call ([SQL query page](sql-query-page.md)). Those records keep one-off SQL text off the server. A saved widget cannot re-run after a reload unless the command is stored with the widget.

## Problem Statement

A person can arrange the existing inbox panels in this browser. They cannot add a personal panel that remembers a SQL command, follows them to another browser, and shows the current rows on Home.

## Objective(s)

* Keep the personal inbox on `/`, and add a widget area on the same page.
* Let a signed-in person add, edit, refresh, reorder, resize, and delete their own widgets.
* Persist each person's widgets on the server, including the SQL for a SQL Query Table.
* Encrypt stored SQL at rest so a copied database file does not show the command.
* Run widget SQL only through the existing query service and `POST /api/v1/query`.

## Scope and Deliverables

### In-Scope

* A `user_widgets` table keyed to `user_id`.
* CRUD for the signed-in person's widgets, on the JSON API and on Home.
* SQL Query Table as the first widget type: title, SQL, optional row limit, optional auto-refresh.
* Encrypted SQL at rest. The widget owner can still read and edit their own command.
* Home rendering of the inbox plus the widget grid, with a no-JavaScript path.
* Query visibility for `user_widgets`: a caller sees only their own rows, and `sql_encrypted` is a secret column.

### Out-of-Scope

* Replacing the inbox, or storing inbox panel order on the user row.
* A second JSON call that accepts SQL text.
* Extra widget types beyond SQL Query Table.
* A phone-app widget screen.
* Letting one person read another person's widgets, including through the query call.
* An Owner screen that dumps every person's saved SQL.

### Deliverables

* This record.
* The table, the widget API, the Home widget area, and the SQL Query Table.

## Technical Requirements

* **Must** keep the personal inbox on `/` and render saved widgets on the same page.
* **Must** store widgets as per-user rows: `id`, `user_id`, `widget_type`, `title`, `sql_encrypted`, `configuration`, `position`, `layout`, `created_at`, and `updated_at`.
* **Must** let a person read, update, and delete only their own widgets. Another person's widget **Must** be treated as missing.
* **Must** encrypt SQL with a server key before it is written. `KEEL_WIDGET_SQL_KEY` holds that key when set. When it is unset, the server keeps the key in a file beside the database, readable by the server owner.
* **Must** return decrypted SQL only to the widget owner, so they can edit the command.
* **Must** require Run SQL queries to create or change a SQL Query Table, and to run its command.
* **Must** run widget SQL through the existing query service. The enhanced Home page **Must** refresh a widget by calling `POST /api/v1/query`. The page **Must Not** add another JSON call that accepts SQL.
* **Must** keep one-off `/query` commands unstored. Saved widget SQL is the exception, and it **Must** stay encrypted at rest.
* **Must** keep `sql_encrypted` out of query results. A query of `user_widgets` **Must** return only the caller's rows.
* **Must** keep Home usable without JavaScript: Add, Edit, Refresh, Delete, Up, Down, and resize are forms.
* **May** drag to reorder and auto-refresh after the widget script has run.
* **Must Not** store query result rows on the widget.
* **Must Not** write SQL text to the Log tracker.

## Consequences

* **Good:** A person can keep personal SQL tables on Home, and those widgets follow the signed-in account. Inbox arrangement stays as it is. Widget SQL uses the same read-only, permission, and visibility rules as `/query`.
* **Bad:** Saved widget SQL is now stored, unlike a one-off query. Losing the encryption key makes saved commands unreadable until the key is restored.
* **Risk:** The running server decrypts SQL to show Edit and to run the command. Anyone who can read the key and the database can recover saved commands. Other signed-in people still cannot.

## System Design

### Technical Stack and Architecture

`user_widgets` lives in SQLite with the rest of Keel. `keel.services.widgets` owns CRUD and encrypts SQL through `keel.services.widget_crypto`. JSON routes sit under `/api/v1/widgets`. Home form posts sit under `/web/widgets`. `GET /` loads the inbox as before, then loads the signed-in person's widgets, decrypts each SQL command, and runs it through the query service so the no-JavaScript page still shows rows. `assets/js/widgets.js` refreshes a card by reading the widget and posting `{sql}` to `/api/v1/query`. Layout is `position` plus a small JSON size. The query snapshot copies only the caller's `user_widgets` rows and drops `sql_encrypted`.

### UML Diagrams

```mermaid
flowchart TD
  home[Person opens Home]
  home --> inbox[Personal inbox]
  home --> widgets[Own saved widgets]
  widgets --> decrypt[Decrypt SQL for the owner]
  decrypt --> query[Existing query service]
  query --> table[Visible rows in the widget]
  widgets --> edit[Owner edits SQL]
  edit --> encrypt[Encrypt SQL at rest]
```

## Supporting Documentation

* [ADR 022: Home page as a personal work inbox](personal-work-inbox.md)
* [Customizable home panels](customizable-home-panels.md)
* [SQL Query Interface](sql-query-interface.md)
* [SQL query page](sql-query-page.md)
* [ADR 009: Server-rendered Jinja2 pages](server-rendered-jinja2.md)
