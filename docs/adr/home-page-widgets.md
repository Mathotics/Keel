# Home page widgets

* **Status:** Accepted
* **Date:** 2027-01-01

> **Amendment (2027-01-01).** KEEL-258. Refreshing a SQL widget updates the heading row count to match the refreshed rows.

## Background

`/` is the acting user's personal inbox ([ADR 022](personal-work-inbox.md)). This browser could fold those lists, and a `keel_home` cookie could hide and reorder them ([Customizable home panels](customizable-home-panels.md)). KEEL-52 asks for saved dashboard widgets whose configuration follows the signed-in person. The first extra widget type is a SQL Query Table. KEEL-53 already accepts one read-only SQL command and returns the rows the caller may see ([SQL Query Interface](sql-query-interface.md)). The query page uses that same call ([SQL query page](sql-query-page.md)). Those records keep one-off SQL text off the server. A saved widget cannot re-run after a reload unless the command is stored with the widget.

Home is now one widget grid. The ten inbox lists are default widget types. A person can delete one and add it back, and can add SQL Query Table, Pie Chart, Bar Chart, and Line Chart widgets beside them.

## Problem Statement

A person could arrange inbox panels in this browser, and could add SQL widgets below that stack. Those were two layouts on one page. The inbox order lived in a cookie. The SQL widgets lived on the account. Empty inbox lists disappeared, while a SQL widget stayed visible.

## Objective(s)

* Render `/` as one widget grid for the signed-in person.
* Seed the ten inbox lists as that person's default widgets.
* Let a signed-in person add, edit, refresh, reorder, resize, and delete their own widgets.
* Persist each person's widgets on the server, including the SQL for a SQL Query Table.
* Encrypt stored SQL at rest so a copied database file does not show the command.
* Run widget SQL only through the existing query service and `POST /api/v1/query`.

## Scope and Deliverables

### In-Scope

* A `user_widgets` table keyed to `user_id`.
* Default inbox widget types: Now, Due or overdue, Due this week, Due this month, Starting or started, Assigned to me, Blocked, In the active sprint, Waiting this cycle, and Completed today.
* CRUD for the signed-in person's widgets, on the JSON API and on Home.
* SQL Query Table: title, SQL, optional row limit, optional auto-refresh.
* Pie Chart, Bar Chart, and Line Chart widgets fed by the same saved SQL. The first result column is the label. Later numeric columns are the values. A pie uses the first numeric column. Bar and line charts draw one series per later numeric column.
* Encrypted SQL at rest. The widget owner can still read and edit their own command.
* Home rendering of one widget grid, with a no-JavaScript path.
* Query visibility for `user_widgets`: a caller sees only their own rows, and `sql_encrypted` is a secret column.

### Out-of-Scope

* A second JSON call that accepts SQL text.
* Extra widget types beyond the inbox lists, SQL Query Table, Pie Chart, Bar Chart, and Line Chart.
* A separate phone-only widget store. The phone app uses the same per-user widgets.
* Reordering or resizing widgets on the phone. Those controls stay on the website.
* Letting one person read another person's widgets, including through the query call.
* An Owner screen that dumps every person's saved SQL.
* Storing fold state on the user row. Collapse stays a `keel_inbox` cookie.

### Deliverables

* This record.
* The table, the widget API, the Home widget grid, the default inbox widgets, the SQL Query Table, and the phone Home widget screen.

## Technical Requirements

* **Must** render `/` as one grid of the signed-in person's widgets.
* **Must** seed the ten inbox widgets once per person, at width 2, in the current default order. Existing SQL widgets **Must** follow those defaults on that first seed.
* **Must** store widgets as per-user rows: `id`, `user_id`, `widget_type`, `title`, `sql_encrypted`, `configuration`, `position`, `layout`, `created_at`, and `updated_at`.
* **Must** record that seeding in `home_widget_seeds`, so deleting every widget leaves Home empty.
* **Must** allow at most one widget of each inbox type per person.
* **Must** let a person read, update, and delete only their own widgets. Another person's widget **Must** be treated as missing.
* **Must** encrypt SQL with a server key before it is written. `KEEL_WIDGET_SQL_KEY` holds that key when set. When it is unset, the server keeps the key in a file beside the database, readable by the server owner.
* **Must** return decrypted SQL only to the widget owner, so they can edit the command.
* **Must** require Run SQL queries to create or change a SQL Query Table or a chart widget, and to run its command. Inbox widgets **Must Not** require that permission.
* **Must** draw a chart widget on the server as SVG, so Home still shows the chart when JavaScript has not run. The first result column **Must** be the label. Later numeric columns **Must** be the values.
* **Must** run widget SQL through the existing query service. The enhanced Home page **Must** refresh a SQL widget by calling `POST /api/v1/query`. The page **Must Not** add another JSON call that accepts SQL.
* **Must** keep one-off `/query` commands unstored. Saved widget SQL is the exception, and it **Must** stay encrypted at rest.
* **Must** keep `sql_encrypted` out of query results. A query of `user_widgets` **Must** return only the caller's rows.
* **Must** keep inbox widget membership, overlap, fold, row counts, pagination, extra columns, and status Move. Every widget, including a SQL Query Table, **Must** use that same foldable heading. Folding a widget **Must** hide its table and its widget controls, and the card **Must** shrink to the heading.
* **Must** let a person sort an inbox widget by its visible columns. The headings **Must** keep the table header style.
* **Must** keep every widget on the layout visible, including an inbox widget with no rows.
* **Must** keep Home usable without JavaScript: Add, Edit, Refresh, Delete, Up, Down, resize, fold, and status Move are forms.
* **Must** show the same widget list on the phone Home screen: default inbox widgets, SQL Query Table widgets, chart widgets, fold, sort, add, edit, refresh, and delete. The phone **Must** read and write those widgets through `/api/v1/widgets`. When the phone cannot reach the server it **Must** show the saved widget list and inbox rows. The phone **Must Not** offer Up, Down, or resize controls.
* **May** drag to reorder and auto-refresh after the widget script has run. Up and Down **May** hide after that script has run, the same way the top-bar Up and Down hide after `nav.js`. Resize stays visible.
* **Must Not** store query result rows on the widget.
* **Must Not** write SQL text to the Log tracker.
* **Must Not** use the `keel_home` cookie for Home layout.

## Consequences

* **Good:** Home is one customizable grid. Inbox lists and SQL tables share order, size, and delete. Those widgets follow the signed-in account. Widget SQL uses the same read-only, permission, and visibility rules as `/query`.
* **Bad:** Empty inbox tables stay on the page. Saved widget SQL is stored, unlike a one-off query. Losing the encryption key makes saved commands unreadable until the key is restored.
* **Risk:** The running server decrypts SQL to show Edit and to run the command. Anyone who can read the key and the database can recover saved commands. Other signed-in people still cannot.

## System Design

### Technical Stack and Architecture

`user_widgets` lives in SQLite with the rest of Keel. `keel.services.widgets` owns CRUD, seeds the inbox defaults, and encrypts SQL through `keel.services.widget_crypto`. JSON routes sit under `/api/v1/widgets`. Home form posts sit under `/web/widgets`. `GET /` seeds defaults if needed, loads the signed-in person's widgets, fills inbox cards from the personal inbox, decrypts each SQL command, and runs it through the query service so the no-JavaScript page still shows rows. `assets/js/widgets.js` refreshes a SQL card by reading the widget and posting `{sql}` to `/api/v1/query`, then writes the heading row count from those rows. After that script has run, CSS hides the Up and Down forms and a heading drag posts the new order. Layout is `position` plus a small JSON size. The query snapshot copies only the caller's `user_widgets` rows and drops `sql_encrypted`. Fold still posts to `/web/inbox`.

### UML Diagrams

```mermaid
flowchart TD
  home[Person opens Home]
  home --> seed[Seed inbox widgets once]
  seed --> grid[Own widget grid]
  grid --> inbox[Inbox widget rows]
  grid --> decrypt[Decrypt SQL for the owner]
  decrypt --> query[Existing query service]
  query --> table[Visible rows in the widget]
  grid --> edit[Owner edits a widget]
  edit --> encrypt[Encrypt SQL at rest]
```

## Supporting Documentation

* [ADR 022: Home page as a personal work inbox](personal-work-inbox.md)
* [Customizable home panels](customizable-home-panels.md)
* [Collapsible home inbox sections](collapsible-home-inbox-sections.md)
* [SQL Query Interface](sql-query-interface.md)
* [SQL query page](sql-query-page.md)
* [ADR 009: Server-rendered Jinja2 pages](server-rendered-jinja2.md)
