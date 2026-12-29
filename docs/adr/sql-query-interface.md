# SQL Query Interface

* **Status:** Accepted
* **Date:** 2026-11-14

> **Amendment (2026-12-25).** The left-out signal does not depend on the submitted command. For anyone who is not an Owner, it is set when any stored row is hidden from that person, worked out from table row counts before the command runs. The command never runs against rows the caller may not see, so neither the signal nor an error can answer a question about a hidden value.
>
> **Amendment (2026-12-28).** [Home page widgets](home-page-widgets.md) stores a saved widget's SQL encrypted at rest. A one-off query command is still not stored. `sql_encrypted` is a secret column, and a query of `user_widgets` returns only the caller's rows.

## Background

KEEL-53 asks for a way to ask the server’s database a question in SQL and get information back. The examples are cross-project counts: issues whose title contains a word, and issues assigned to someone in a date range when they also have a label. Keel already reads and writes the database for its own pages and API. This call is a separate layer for the person using Keel. Role checks already decide which projects appear in the project list and which parts of a project a person can open ([Role-based access](role-based-access.md)). The Log tracker already records signed-in calls and leaves request bodies out ([Log tracker](log-tracker.md)). The app’s own database access stays as it is ([SQLite, SQLAlchemy, and Alembic](sqlite-sqlalchemy-alembic.md)).

## Problem Statement

A person can answer those questions only by opening issues one by one. There is no call that accepts a question in SQL, returns only the rows that person is allowed to see, and records that the question was asked.

## Objective(s)

* Let a person who is allowed to run a query submit one read-only SQL command and receive the rows they are allowed to see.
* Refuse a command that would change the database, and refuse a command that asks for a secret column.
* Leave out rows the person cannot already access, without naming a project they cannot see.
* Record the attempt on the Log tracker without storing the SQL text.
* Keep a row maximum and a time maximum in server settings, both off until an operator sets them.

## Scope and Deliverables

### In-Scope

* One query call. It is the only call that accepts SQL text.
* A new global permission to use that call. Every Owner is granted it, including an Owner added later. No other role receives it until someone grants it on the existing Access page. The Access page shows it as granted for each Owner.
* Results limited to rows the caller is allowed to see, with a signal when any rows were left out.
* Refusal, with no rows, for a changing command or a secret column.
* A Log tracker line for that call with who, when, and whether it succeeded. The SQL text is not on the line and is not stored.
* Two server settings, a maximum number of rows and a maximum time, in the same `KEEL_` / `.env` settings as log retention. Either can be turned off. Both start off. There is no settings page.

### Out-of-Scope

* A page, a top-bar link, or a phone screen for typing SQL. That is a later issue, recorded in [SQL query page](sql-query-page.md).
* Saving queries, or a second call that also accepts SQL.
* Replacing the way Keel’s own pages and API read and write the database.
* Changing which projects or issue fields a person can open outside this call.

### Deliverables

* This record.
* The permission, the query call, the row and time settings, and the log line for the attempt.

## Technical Requirements

* **Must** require the query permission to run a query. Every Owner is granted that permission, including an Owner added later. No other role includes it until someone grants it. The existing Access page lists it, shows it as granted for each Owner, and can grant it to someone else.
* **Must** accept the query only on this one call.
* **Must** accept one command that only reads, and return the column names and the visible rows.
* **Must** refuse a command that changes the database, and refuse a submission that contains more than one command, such as a second command after a semicolon. The response has no rows and names the kind of refusal without repeating the submission. The attempt is still logged.
* **Must** refuse the whole query when it asks for a password hash, an API token, or a session cookie, including when an Owner asks. The response has no rows, does not include the secret value, and does not repeat the command.
* **Must** return a project’s listing fields when that project is on the caller’s project list.
* **Must** return records inside a project only when the caller can access that part of the project. Issues, comments, labels, sprints, schedules, and the records that sit on them follow the permission for that part.
* **Must** return nothing about a project that is not on the caller’s project list: no project row and no records from inside it.
* **Must** return admin rows (users, the log, access grants) only to an Owner. Anyone else receives none of those rows.
* **Must** say when any rows were left out. That signal does not name a hidden project and does not give a count of hidden rows.
* **Must** keep a count or other summary to the visible rows only, and still say when anything was left out.
* **Must** log who ran the query, when, and whether it succeeded. A person who can open the Log tracker can see that line.
* **Must** keep the row maximum and the time maximum in server settings, both off on a new server, with either one able to be turned off again. There is no page for editing them.
* **May** return an empty success when the query matches no visible rows.
* **Must**, when a row maximum is set and the visible listing is longer, return that many rows in the query’s own order and say that more visible rows exist.
* **Must**, when a time maximum is set and the query exceeds it, fail the call with no rows and log the failure.
* **Must Not** store the SQL text in the log or anywhere else.
* **Must Not** add a query page or a phone screen in this issue.
* **Must Not** change data when a query runs.
* **Must Not** offer a second call that accepts SQL text.

## Consequences

* **Good:** A person who has been granted the permission can answer cross-project questions from the rows they are already allowed to see. An Owner can inspect admin data through the same call. A log reader sees that a query ran and cannot recover the command.
* **Bad:** After the call, nobody can read back what was asked, including an Owner. A listing has no cap until an operator sets one.
* **Risk:** A summary can be mistaken for a whole-database count. The omitted-rows signal says the result is limited to what the caller can see, and it does not say what was removed. A slow query waits until a time maximum is configured.

## System Design

### Technical Stack and Architecture

The same signed-in JSON API, the same Access page, and the same Log tracker. The new entry point is one query call, gated by a new global permission that appears on the Access page. Every Owner is granted that permission. The project list and the existing project permissions decide which project fields and which records inside a project come back. An Owner receives admin rows, and a secret column is still refused. The Log tracker records this call the same way it records other API calls: who, when, and the outcome, with the command left out. Log retention settings stay the pattern for the new row and time settings. The query page is a later issue. How a command is kept read-only, and how hidden rows stay out of joins and counts, is left for `/blueprint`.

A query that asks for the database’s table list follows the same split as other rows. An Owner sees the full list. Anyone else sees only work tables they can query, and is told that rows were left out.

### UML Diagrams

```mermaid
flowchart TD
  caller[Caller submits one SQL command]
  caller --> gate{Holds the query permission}
  gate -->|no| forbidden[Forbidden with no rows]
  gate -->|yes| shape{One read-only command and no secret column}
  shape -->|no| refused[Refused with no rows]
  shape -->|yes| visible[Keep rows the caller is allowed to see]
  visible --> answer[Return those rows and say if any were left out]
  forbidden --> logLine[Log who, when, and the result]
  refused --> logLine
  answer --> logLine
```

## Supporting Documentation

* [Role-based access](role-based-access.md)
* [Log tracker](log-tracker.md)
* [SQLite, SQLAlchemy, and Alembic](sqlite-sqlalchemy-alembic.md)
