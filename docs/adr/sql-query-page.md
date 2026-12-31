# SQL query page

* **Status:** Accepted
* **Date:** 2026-12-25

## Background

KEEL-53 added one signed-in call that accepts one read-only SQL command and returns the rows the caller is allowed to see ([SQL Query Interface](sql-query-interface.md)). That record left the page, the top-bar or Admin link, and the phone screen for a later issue. KEEL-254 is that page. Keel already renders signed-in pages on the server and enhances them with local JavaScript ([ADR 009](server-rendered-jinja2.md)). Role checks already decide who may run a query ([Role-based access](role-based-access.md)).

## Problem Statement

A person who holds Run SQL queries can send a command only by calling the JSON API. There is no page on the site for writing that command, seeing the visible schema, reading the rows, or retrying a recent command.

## Objective(s)

* Give a person who holds Run SQL queries a page for one SQL command and the rows they are allowed to see.
* Show the tables and columns that person may query, without secret columns or sensitive tables.
* Keep writes, secret columns, hidden rows, and SQL storage on the rules KEEL-53 already set.
* Keep the page usable without JavaScript, and keep every asset on this server.

## Scope and Deliverables

### In-Scope

* A signed-in page at `/query`, with a top-bar Query button when the person holds Run SQL queries.
* A schema listing for that page. The listing does not accept SQL.
* An editor, Run / Clear / Format, results, messages, and local history of the last 10 commands.
* A plain form fallback that posts the same command through the existing query service.
* The same page on a narrow window.

### Out-of-Scope

* A second call that accepts SQL text.
* Saving queries on the server, or writing the SQL into the Log tracker.
* A phone-app screen.
* Changing which rows the query call returns.
* A settings page for the row and time maxima.

### Deliverables

* This record.
* The outline in [SQL query page](../design/sql-query-page.md).
* The page, the schema listing, and the top-bar Query button.

## Technical Requirements

* **Must** require Run SQL queries to open the page, to list the schema, and to run a command from the page.
* **Must** show a Query button in the top-bar section menu when the person holds Run SQL queries, and hide that button otherwise.
* **Must** send SQL from the page only to the existing query call, or to the form fallback that uses the same service.
* **Must** list only tables the caller may query. Secret columns and sensitive tables **Must Not** appear. Sensitive tables are `api_tokens`, `auth_sessions`, `password_reset_tokens`, `login_failures`, `phone_devices`, and `phone_topics`.
* **Must** hide admin tables from anyone who is not an Owner, matching the query call.
* **Must** refuse a write, a second command, or a secret column with the same coded messages as the query call, and show those messages on the page.
* **Must** keep the SQL text out of the Log tracker and out of every server store. History of the last 10 commands **May** stay in this browser. Saved home-widget SQL is the exception in [Home page widgets](home-page-widgets.md), and that stored command **Must** stay encrypted at rest.
* **Must** keep a no-JavaScript path: a textarea and a Run form.
* **Must** serve editor, highlight, and page scripts from `/assets`.
* **Must Not** load an editor or any other asset from a remote origin.
* **Must Not** add a package manager, bundler, or front-end framework for this page.
* **Must Not** accept SHOW. SQLite has no SHOW command. The accepted starters stay SELECT, WITH, and EXPLAIN.
* **Must Not** add a separate SQLite user role. Read-only execution stays the snapshot and authorizer already used by the query call.

## Consequences

* **Good:** A person who holds the permission can write a command on the site, see the schema they may query, and read the visible rows. A refused command shows the same reason the API already returns.
* **Bad:** History lives in one browser and is gone in another. The fallback form re-renders on POST so the SQL is not placed in the address bar.
* **Risk:** A sidebar click can still produce a command the server refuses, such as `SELECT * FROM users`. The page shows that refusal and does not return the secret.

## System Design

### Technical Stack and Architecture

`GET /query` renders the page. `GET /api/v1/query/schema` returns the visible tables, columns, and types. The enhanced page posts `{sql}` to `POST /api/v1/query`. The fallback posts the same text to `/web/query`, which calls the same service and re-renders the page. Schema listing reuses the query snapshot rules: secret columns stay out, sensitive tables stay out, and a non-Owner sees no admin tables.

The editor is a local script. It numbers lines, highlights SQL, indents, and suggests names from the schema listing. History and the last result stay in the browser. Elapsed time is measured on the page around the query call.

### UML Diagrams

```mermaid
flowchart TD
  open[Person opens /query]
  open --> gate{Holds Run SQL queries}
  gate -->|no| forbidden[Forbidden page]
  gate -->|yes| page[Query page and schema sidebar]
  page --> run[Run one command]
  run --> call[Existing query service]
  call --> result[Visible rows or a refusal]
  result --> logLine[Log who, when, and the result]
```

## Supporting Documentation

* [SQL Query Interface](sql-query-interface.md)
* [SQL query page outline](../design/sql-query-page.md)
* [ADR 009: Server-rendered Jinja2 pages](server-rendered-jinja2.md)
* [Role-based access](role-based-access.md)
* [UI design](../design/ui.md)
