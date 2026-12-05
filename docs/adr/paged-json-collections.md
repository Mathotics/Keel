# Page JSON collections and index search text

* **Status:** Accepted
* **Date:** 2026-12-05

## Background

[ADR 010](versioned-json-api.md) left pagination out of scope because Keel then had one to three people and every collection fit in one response. The JSON lists — project issues, completion times, users, sprints, comments, history, the board, the backlog, notifications, and series — still return every matching row. Find, lookup, and the request-log path filter match with `LIKE '%needle%'`, which cannot use a normal index. A project of about ten thousand issues makes both the list calls and the search scans grow with the table.

The phone app and the Cursor agent skill read those lists as a single JSON array.

## Problem Statement

A list call loads every row for that collection, and a substring search scans every candidate row. Both costs grow with the data rather than with the page the caller is looking at. Changing the JSON shape to an envelope would break the phone and the agent skill, which still expect an array.

## Objective(s)

- Cap every long JSON collection so one call cannot load the whole table.
- Keep the response body a JSON array.
- Tell the caller how to fetch the next page.
- Keep substring search fast at about ten thousand issues.
- Teach the phone and the agent skill to follow pages.

## Scope and Deliverables

### In-Scope

- `limit` and `offset` on the collections named above, with a default and a maximum.
- Page headers on those responses, plus `X-Has-Unread` on notifications.
- The phone walking those pages, including merging board cards back into columns and lanes.
- The bell using `X-Has-Unread` instead of scanning the whole inbox.
- FTS5 trigram indexes for issue text and keys, comment bodies, project text, sprint text, user names, and request-log paths, maintained by triggers.
- Needles shorter than three characters staying on `LIKE`.

### Out-of-Scope

- Paging projects, labels, children, dependencies, token lists, or the issues embedded in one sprint.
- Cursor pagination.
- Changing the HTML pages, which already load through the services rather than these JSON lists.
- A second API version.

### Deliverables

- Paged JSON routes and the FTS5 schema.
- Updated phone client, bell script, API reference, and agent skill.

## Technical Requirements

* **Must** accept `limit` (default 100, maximum 200) and `offset` (default 0) on the collections in scope.
* **Must** return the page as a JSON array, in the same order the full list used.
* **Must** send `X-Total-Count`, `X-Limit`, and `X-Offset`.
* **Must** send `X-Has-Unread` of `1` or `0` on the notification list, including unread notices that are not on the current page.
* **Must** apply the limit in the query for issues, comments, history, sprints, users, series, notices, backlog rows, board cards, and completion times.
* **Must** leave an omitted `limit` capped at the default, so an old caller cannot request the whole table.
* **Must** answer a substring of three or more characters from the FTS5 trigram index for the fields find, lookup, and the request-log path filter already search.
* **Must** keep a shorter needle on escaped `LIKE`, because a trigram cannot match it.
* **Must** keep the indexes updated when the source rows change, including a rebuild of issue keys when a project key changes.
* **May** omit a completion-time row only when the issue is not Done. A Done issue on the page always has a time.
* **Must Not** wrap the array in an envelope.
* **Must Not** let `limit` exceed 200.

## Consequences

* **Good:** One call stays bounded. A client that needs every row loops on `offset`. Search of a large issue table uses the trigram index instead of a full scan.
* **Bad:** A caller that ignored paging and assumed one response held every row now sees at most 100. The phone and the skill have to loop. The board response for one page can omit cards that sit on a later page.
* **Risk:** A trigram query is case-insensitive Unicode folding, while SQLite `LIKE` is only ASCII-insensitive. A short needle still uses `LIKE`, so the two paths can disagree on non-ASCII case. Mitigated by keeping the same needle on one path for the whole query.
* **Risk:** External content is not used, so the index stores a second copy of the searched text. Mitigated by updating it only from triggers on the columns that are indexed.

## System Design

### Technical Stack and Architecture

`keel.api.paging` reads `limit` and `offset` and writes the page headers. Each list service applies the window in SQL and counts the unpaged rows. The board counts the cards that match its filters, then groups only the page. Completion times page Done issues by id.

`keel.db.search` creates the FTS5 tables and triggers. `create_all` and the Alembic revision both install them, and the revision backfills rows that already exist. Find, lookup, and the request-log path filter call `MATCH` when the needle is long enough and fall back to `LIKE` otherwise.

The phone's `readAll` follows `X-Total-Count`. `readBoard` merges each page of cards into the columns and lanes already received. A response with no total header is treated as a single unpaged array so an older server still loads.

### UML Diagrams

```mermaid
sequenceDiagram
  participant Phone
  participant API as "/api/v1"
  participant DB

  Phone->>API: GET issues?limit=200&offset=0
  API->>DB: COUNT plus LIMIT/OFFSET
  API-->>Phone: array, X-Total-Count
  Phone->>API: GET issues?limit=200&offset=200
  API-->>Phone: next array
```

## Supporting Documentation

* [ADR 010](versioned-json-api.md)
* [API reference](../design/api.md)
* [Data model](../design/data-model.md)
