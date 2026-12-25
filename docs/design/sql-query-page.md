# SQL query page

KEEL-254 asks for a page where a person who holds Run SQL queries can write one command and read the rows they are allowed to see. The query call, the permission, the secret-column refusal, and the log line already exist ([SQL Query Interface](../adr/sql-query-interface.md)). This note records the page requirements that earlier record left for a later issue. The behavior decision is [SQL query page](../adr/sql-query-page.md).

## Already decided

* One signed-in call accepts SQL: `POST /api/v1/query`.
* The call requires Run SQL queries. Every Owner holds it. No other role includes it until someone grants it.
* One read-only command is accepted. A write, a second command, or a secret column is refused with no rows.
* Results are limited to rows the caller can already see. `omitted` says that the database holds rows hidden from the caller. It is the same for every command, so it cannot reveal a hidden value.
* Admin rows come back only to an Owner.
* The Log tracker records who, when, and the result. The SQL text is not stored.
* There is no phone screen for this work unless a later issue asks for one. The same page serves a narrow window.

## Page

* Path `/query`. The top bar shows a Query button when the signed-in person holds Run SQL queries. A person without that permission does not see the button.
* A person without that permission receives the forbidden page.
* Wide layout: schema sidebar on the left; editor and toolbar on the top right; results and messages on the bottom right.
* Narrow layout: the same parts stack in that order.

## Schema sidebar

* A collapsible tree of tables the caller may query, each with its columns and data types.
* A single click on a table opens or closes its columns. A double click on a table or a column inserts that name into the editor. A single click on a column also inserts that column name.
* Secret columns (`password_hash`, `token_hash`, `token`, `topic`) never appear.
* Sensitive tables never appear: `api_tokens`, `auth_sessions`, `password_reset_tokens`, `login_failures`, `phone_devices`, and `phone_topics`.
* Search-index tables and their shadow tables never appear.
* An Owner sees the remaining admin tables, including `users` without `password_hash`. Anyone else sees only work tables they can query.
* The sidebar is filled from `GET /api/v1/query/schema`. That call does not accept SQL.

## Editor and toolbar

* Multi-line SQL field with line numbers, SQL highlighting, indent on Enter, and suggestions for table names, column names, and SQL keywords.
* Keel stays on server-rendered pages and local vanilla JavaScript ([ADR 009](../adr/server-rendered-jinja2.md)). The editor is a local script, not a remote library.
* Run Query, also Ctrl+Enter and Cmd+Enter. Clear empties the editor. Format SQL rewrites the current text.
* Without JavaScript, the same page is a labeled textarea and a Run form that posts to `/web/query`.

## Results and messages

* Results and Messages are two tabs of one output panel. The selected tab is the one whose contents are showing.
* Results is a scrollable table. A long listing is paged in the browser.
* Download CSV and Download JSON sit in a bar above the results table and save the rows currently on the page.
* Messages shows elapsed milliseconds, the number of rows returned, `omitted`, `truncated`, and the server's refusal message.
* While a query runs, the page shows a loading state and does not start a second run.

## History

* This browser keeps the last 10 executed queries with timestamps. Choosing one puts that SQL back in the editor. The server still does not store the SQL.

## Security the page relies on

* The existing query call remains the only call that accepts SQL. The page does not add a second SQL call.
* Read-only enforcement stays on the server: one read command, an in-memory snapshot of visible rows, and a SQLite authorizer. SQLite has no separate database user role.
* The page does not offer SHOW. SQLite has no SHOW command. SELECT, WITH, and EXPLAIN remain the accepted starters.
