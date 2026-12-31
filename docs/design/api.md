# API reference

The JSON API served under `/api/v1`, used by the browser's scripts, the `keel` CLI, and any external caller alike ([ADR 010](../adr/versioned-json-api.md)). Entities and their attributes are defined in the [data model](data-model.md).

Collections are nested under their parent; single resources are flat, so a client holding only an issue identifier can act on it.

## Conventions

* All request and response bodies are JSON. Timestamps are ISO 8601 in UTC.
* Effort is exchanged as whole minutes in `estimate_minutes`, `remaining_minutes`, and `spent_minutes`; the shorthand of [ADR 012](../adr/issue-realization.md) is a user-interface concern, not a wire format. `story_points` is a whole number, or null when unset.
* Cost is exchanged as whole cents in `planned_value_cents` (PV), `earned_value_cents` (EV), and `actual_cost_cents` (AC). The project `currency` (default `USD`) is the unit shown for those amounts. Entry on the website and phone accepts a bare number or the formatted value, and refuses a symbol or code for a different currency ([Cost estimation](../adr/cost-estimation.md), [Project currency](../adr/project-currency.md)).
* `PATCH` bodies are partial: only supplied fields change. Sending `null` clears a nullable field.
* The acting user is the signed-in person ([Password login](../adr/password-login.md)). Browsers send the `keel_session` cookie. Scripts send `Authorization: Bearer`. A bearer header that does not match a live token does not fall through to the cookie. `X-Keel-User` is ignored. The acting user defaults an issue's reporter and a comment's author, and names person-driven field history on the issue page ([ADR 025](../adr/ADR-025.md)).
* Enumerated values on the wire are the stored strings: types `epic`, `story`, `subtask`; priorities `p1`, `p2`, `p3`, `p4`, `p5`; statuses `todo`, `in_progress`, `in_review`, `blocked`, `done`, `cancelled`; sprint states `planned`, `active`, `completed`; sprint cadences `off`, `weekly`, `two_weeks`, `monthly`, `every_n_days`; series states `active`, `paused`; spawn modes `calendar`, `after_closed`; sprint bases `due_on`, `start_on`, `created_on`; recurrence `daily`, `weekly`, `monthly`, `yearly`; dependency kinds `blocks`, `relates_to`.
* Long JSON collections are paged ([Page JSON collections](../adr/paged-json-collections.md)). `limit` defaults to 100 and cannot exceed 200. `offset` defaults to 0. The body stays a JSON array of that page. `X-Total-Count`, `X-Limit`, and `X-Offset` say where the page sits. This applies to project issues, completion times, users, sprints, comments, history, the board (one page of cards, same column and lane shape), the backlog, notifications, and series. Notifications also send `X-Has-Unread` (`1` or `0`) so a client can see an older unread notice without loading every row. Projects, labels, children, dependencies, and a sprint's embedded issues are still returned in full.

## Users

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/users` | List users |
| `POST` | `/api/v1/users` | Create a user — `{display_name, password, email, username?}`. `username` defaults to the display name. `email` is required and unique |
| `GET` | `/api/v1/users/{user_id}` | Read a user |
| `PATCH` | `/api/v1/users/{user_id}` | Rename a user's display name |
| `DELETE` | `/api/v1/users/{user_id}` | Delete, refused while referenced or when deleting yourself |
| `GET` | `/api/v1/profile` | The signed-in user, including `email`, `first_name`, `last_name`, and `date_of_birth`. The user list does not include those fields |
| `PATCH` | `/api/v1/profile` | Change your display name and username — `{display_name, username}` are required. Optional `email`, `first_name`, `last_name`, and `date_of_birth` change only when sent. `null` or `""` clears a name, and `null` clears the date. Email is required on a profile that has none, and `null` or `""` does not clear it |
| `POST` | `/api/v1/password-resets` | Public. `{username}` sends a one-hour reset link when that profile has an email and `KEEL_PUBLIC_URL` is an absolute http(s) address. The link uses that address, not the request Host. A repeat for that person within 5 minutes, or a request past 8 from one address in 15 minutes, sends nothing and leaves a live link in place. Always the same `notice` for a non-blank username. A blank username is 422 |
| `POST` | `/api/v1/username-lookups` | Public. `{email}` emails the username when one profile has that address. The same 5-minute per-person cooldown and 8-per-address limit apply, and a repeat sends nothing. Always the same `notice`. A blank address is 422 |
| `POST` | `/api/v1/profile/password` | Change your password — `{current_password, new_password, confirm_password}` |
| `GET` | `/api/v1/profile/tokens` | List your API tokens (prefix, label, timestamps; no secret) |
| `POST` | `/api/v1/profile/tokens` | Create a token — `{label}`. The response includes `token` once |
| `PATCH` | `/api/v1/profile/tokens/{token_id}` | Rename one of your tokens — `{label}` |
| `DELETE` | `/api/v1/profile/tokens/{token_id}` | Revoke a token |
| `POST` | `/api/v1/login` | Public. Check username and password — `{username, password, label}` — and return a new personal token once (`token`, `token_id`, `label`, `username`, `display_name`). `label` is the device name. Wrong credentials are 401 with one message. Too many attempts are 429 |

## Projects

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/projects` | List projects |
| `POST` | `/api/v1/projects` | Create — `{key, name, description, readme}`; also creates the board |
| `GET` | `/api/v1/projects/{project_id}` | Read a project |
| `PATCH` | `/api/v1/projects/{project_id}` | Rename, redescribe, set the README, or set sprint cadence and sprints in advance; `key` is immutable |
| `DELETE` | `/api/v1/projects/{project_id}` | Delete, cascading its contents |
| `GET` | `/api/v1/projects/{project_id}/notes` | Note sections and their pages |
| `POST` | `/api/v1/projects/{project_id}/notes/sections` | Add a section — `{title}` |
| `PATCH` | `/api/v1/notes/sections/{section_id}` | Rename a section — `{title}` |
| `DELETE` | `/api/v1/notes/sections/{section_id}` | Delete a section and its pages |
| `POST` | `/api/v1/notes/sections/{section_id}/pages` | Add a page — `{title, body}` |
| `GET` | `/api/v1/notes/pages/{page_id}` | Read a page |
| `PATCH` | `/api/v1/notes/pages/{page_id}` | Change a page title or body |
| `DELETE` | `/api/v1/notes/pages/{page_id}` | Delete a page |
| `GET` | `/api/v1/notes/pages/{page_id}/comments` | Comments on a page, oldest first |
| `POST` | `/api/v1/notes/pages/{page_id}/comments` | Add a comment — `{body}`. Does not change the page |
| `DELETE` | `/api/v1/notes/comments/{comment_id}` | Remove a note comment |

A project's `sprint_cadence` is `off` (the default), `weekly`, `two_weeks`, `monthly`, or `every_n_days`. `every_n_days` requires `sprint_cadence_days` of at least 1. Turning cadence on opens a sprint immediately if none is active ([ADR 019](../adr/auto-sprint-cadence.md)). `sprint_ahead` is how many upcoming sprints to keep planned (0–12, default 0); 0 creates the next window only at rollover ([Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)). `currency` is an ISO 4217 alphabetic code, `USD` until a project owner chooses another. Changing it does not convert stored amounts ([Project currency](../adr/project-currency.md)). `readme` is the homepage Markdown body, empty until set, and separate from `description` ([Project README homepage](../adr/project-readme.md)). Notes are sections and pages, separate from the README ([Project notes](../adr/project-notes.md)). A page body is Markdown source. Comments on a page are a separate list and do not change that body.

## Issues

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/projects/{project_id}/issues` | List, filterable |
| `POST` | `/api/v1/projects/{project_id}/issues` | Create; assigns the next per-project number |
| `GET` | `/api/v1/issues/{issue_id}` | Read, including rollup totals |
| `PATCH` | `/api/v1/issues/{issue_id}` | Update any mutable field |
| `DELETE` | `/api/v1/issues/{issue_id}` | Delete, refused when it has children |
| `GET` | `/api/v1/issues/{issue_id}/children` | Direct children |
| `GET` | `/api/v1/issues/{issue_id}/history` | Field changes, oldest first: actor, field, from, to, and time |
| `GET` | `/api/v1/labels` | List the global label catalog |

Filters on the list endpoint: `type`, `status`, `priority`, `assignee_id`, `sprint_id`, `parent_id`, `unscheduled` (a boolean selecting issues with no sprint), `label` (a normalized name), and `unlabeled` (issues with no labels).

Create body:

```json
{
  "type": "story",
  "title": "Rework the onboarding script",
  "description": "",
  "definition_of_done": "",
  "location": "",
  "target_release": "",
  "status": "todo",
  "priority": "p4",
  "impact": null,
  "risk_assessment": null,
  "parent_id": null,
  "sprint_id": null,
  "assignee_id": 2,
  "approver_id": null,
  "estimate_minutes": 180,
  "spent_minutes": null,
  "story_points": null,
  "business_value": null,
  "start_at": "2026-09-14T09:00:00Z",
  "due_at": "2026-09-15T17:00:00Z",
  "labels": ["onboarding"]
}
```

Optional `client_key` is 16 to 64 letters, digits, hyphens, or underscores. The first create with a key files the issue. A later create with that same key, the same project, and the same reporter returns that issue and does not file another, even when the second body differs. A blank or omitted key files a new issue every time, so two chores with the same title still both exist. A key with the wrong shape is `issue.invalid`. A key that already belongs to another project or reporter is `issue.duplicate_submit` ([One create per submit](../adr/one-create-per-submit.md)).

Response body, with the fields the interface needs added:

```json
{
  "id": 41,
  "key": "KEEL-12",
  "project_id": 1,
  "number": 12,
  "type": "story",
  "title": "Rework the onboarding script",
  "description": "",
  "definition_of_done": "",
  "location": "",
  "target_release": "",
  "status": "todo",
  "priority": "p4",
  "impact": null,
  "risk_assessment": null,
  "parent_id": null,
  "sprint_id": null,
  "reporter_id": 1,
  "assignee_id": 2,
  "approver_id": null,
  "estimate_minutes": 180,
  "remaining_minutes": 180,
  "spent_minutes": null,
  "story_points": null,
  "business_value": null,
  "planned_value_cents": 10000,
  "earned_value_cents": null,
  "actual_cost_cents": null,
  "start_at": "2026-09-14T09:00:00Z",
  "due_at": "2026-09-15T17:00:00Z",
  "labels": ["onboarding"],
  "rollup": {
    "estimate_minutes": 420,
    "remaining_minutes": 300,
    "spent_minutes": null,
    "descendants": 4,
    "descendants_done": 1,
    "descendants_cancelled": 0,
    "planned_value_cents": 10000,
    "earned_value_cents": null,
    "actual_cost_cents": null,
    "budget_at_completion_cents": 10000,
    "estimate_at_completion_cents": null,
    "schedule_performance_index": null,
    "cost_performance_index": null
  },
  "unresolved_blockers": 2,
  "created_at": "2026-08-31T14:02:11Z",
  "updated_at": "2026-08-31T14:02:11Z"
}
```

`rollup` covers the issue and all its descendants ([ADR 012](../adr/issue-realization.md)); the issue's own `estimate_minutes`, `remaining_minutes`, and `spent_minutes` are never overwritten by it. Spent time sums the same way as the estimate: cancelled descendants stay in the total, and an unset value contributes nothing. The same rollup sums `planned_value_cents`, `earned_value_cents`, and `actual_cost_cents`, including cancelled descendants, and leaves an unset amount out of the total. `budget_at_completion_cents` is that planned total. `estimate_at_completion_cents` is actual + (budget − earned) when all three totals are present. `schedule_performance_index` is earned / planned and `cost_performance_index` is earned / actual, each rounded half up to four decimal places, and null when the divisor is missing or zero. Those four figures are calculated; a `PATCH` cannot set them ([Cost estimation](../adr/cost-estimation.md)). Progress counts *Done* descendants separately from *Cancelled* ones ([ADR 020](../adr/cancelled-status.md)). Moving a card on the board is a `PATCH` of `status`; moving an issue into or out of a sprint is a `PATCH` of `sprint_id`. `sprint_id` may name any sprint of the same project, including a completed one. `null` unschedules the issue. The HTML sprint menus list active and planned sprints and leave completed ones out ([Sprint assignment choices](../adr/sprint-assignment-choices.md)). `labels` is a list of names; a `PATCH` that names `labels` replaces the set, and `[]` clears it ([ADR 031](../adr/ADR-031.md)). `description` and `definition_of_done` are plain text, trimmed on write, and default to the empty string; the interface renders them as Markdown ([ADR 017](../adr/markdown-descriptions-and-comments.md), [Issue definition of done](../adr/issue-definition-of-done.md)). `location` is plain text, trimmed on write, at most 300 characters, and defaults to the empty string. It is not Markdown ([Issue location](../adr/issue-location.md)). `target_release` is the same shape of optional short text, naming the release the work is aimed at ([Issue target release](../adr/issue-target-release.md)). `approver_id` is an optional user id, unset until set. A `PATCH` that omits it leaves the stored user alone, and `null` clears it. Setting it does not change status or notify anyone ([Issue approver](../adr/issue-approver.md)). `risk_assessment` is an optional rank, unset until set. A `PATCH` that omits it leaves the stored value alone, and `null` clears it ([Issue risk assessment](../adr/issue-risk-assessment.md)).

## Projections

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/projects/{project_id}/board` | Columns in workflow order, each with its issues |
| `GET` | `/api/v1/projects/{project_id}/backlog` | Unscheduled, unfinished issues, oldest first |
| `GET` | `/api/v1/projects/{project_id}/completion-times` | When each Done issue was completed: `[{issue_id, completed_at}]` |

The board accepts a repeated `type` parameter to filter card types, an `assignee` parameter (`unassigned` or a user id) to filter by assignee, a `sprint` parameter (`unscheduled` or a sprint id) to filter by sprint, and a `label` parameter (`unlabeled` or a label name) to filter by label. The JSON body always includes `lanes` grouping the same cards by sprint, including Unscheduled. Done and Cancelled issues in a completed sprint are omitted, and that sprint is not a lane unless it still has other cards ([Completed sprints off the board](../adr/completed-sprints-off-the-board.md)). All include `unresolved_blockers` per issue so markers render without a second request ([ADR 014](../adr/cross-project-dependencies.md)). The HTML board stacks a row of columns per lane by default (`by=sprint`); `by=status` restores one shared row of columns. Minimizing or hiding a sprint row is a browser cookie on that HTML page and does not change this JSON body ([Collapsible board sprint lanes](../adr/collapsible-board-sprint-lanes.md)).

## Sprints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/projects/{project_id}/sprints` | List, filterable by `state` |
| `POST` | `/api/v1/projects/{project_id}/sprints` | Create — `{name, goal, starts_on, ends_on}`, state `planned` |
| `GET` | `/api/v1/sprints/{sprint_id}` | Read, including its issues |
| `PATCH` | `/api/v1/sprints/{sprint_id}` | Update name, goal, or dates |
| `DELETE` | `/api/v1/sprints/{sprint_id}` | Delete; its issues are unscheduled, not deleted |
| `POST` | `/api/v1/sprints/{sprint_id}/start` | `planned` to `active`, refused if another is active |
| `POST` | `/api/v1/sprints/{sprint_id}/complete` | `active` to `completed`, carrying unfinished work forward |

Completion returns what moved:

```json
{
  "sprint": { "id": 7, "state": "completed" },
  "carried_over": 3,
  "carried_to_sprint_id": 8
}
```

`carried_to_sprint_id` is null when no planned sprint remained, meaning the issues returned to the backlog ([ADR 013](../adr/planning-realization.md)).

## Series

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/projects/{project_id}/series` | List repeating series |
| `POST` | `/api/v1/projects/{project_id}/series` | Create a series and spawn copies now |
| `GET` | `/api/v1/series/{series_id}` | Read a series |
| `PATCH` | `/api/v1/series/{series_id}` | Update the recipe or state |
| `POST` | `/api/v1/series/{series_id}/pause` | Pause (no new copies) |
| `POST` | `/api/v1/series/{series_id}/resume` | Resume spawning |
| `DELETE` | `/api/v1/series/{series_id}` | Delete the recipe; existing issues stay |

Issues spawned from a series include `series_id` and `occurrence_on`. Each series may store start as days **before** the occurrence plus minutes-of-day, and due as days **after** plus minutes-of-day. Omit either pair, or send null, and copies leave that timestamp unset; a null on update clears it. `sprint_basis` may be `due_on`, `start_on`, or `created_on`, and `priority` is the same `p1`–`p5` rank copied onto each new copy ([ADR 021](../adr/repeating-work-scheduling-manager.md), [ADR 029](../adr/ADR-029.md), [Series recipe priority](../adr/series-recipe-priority.md)). `labels` is a list of names, the same catalog as issues. Create and `PATCH` replace the set; an omitted `PATCH` leaves it alone, and `[]` clears it. Omitting `labels` on create copies them from `seed_issue_id` when that field is set. New copies inherit the recipe set. Saving the recipe does not retag copies that already exist ([Series recipe labels](../adr/series-recipe-labels.md)). After the series is deleted those become `null` and the issue keeps `former_series_title` and `former_series_cadence` ([ADR 028](../adr/ADR-028.md)).

## Dependencies

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/issues/{issue_id}/dependencies` | Grouped as `blocks`, `blocked_by`, `relates_to` |
| `POST` | `/api/v1/dependencies` | Create — `{source_id, target_id, kind}` |
| `DELETE` | `/api/v1/dependencies/{dependency_id}` | Remove a link |

Source and target may belong to different projects; each entry carries its issue's project key so the interface can label a cross-project link.

## Comments

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/issues/{issue_id}/comments` | List, oldest first |
| `POST` | `/api/v1/issues/{issue_id}/comments` | Create — `{body}`; author defaults to the acting user |
| `DELETE` | `/api/v1/comments/{comment_id}` | Remove a comment |

## Notifications

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/notifications` | List the signed-in person's notices, newest first. Paged. `X-Has-Unread` is `1` or `0` |
| `DELETE` | `/api/v1/notifications` | Delete every notice for the signed-in person |
| `POST` | `/api/v1/notifications/{notice_id}/read` | Mark one notice read |
| `DELETE` | `/api/v1/notifications/{notice_id}` | Delete one notice |
| `GET` | `/api/v1/notifications/preferences` | The signed-in person's channel grid |
| `PUT` | `/api/v1/notifications/preferences` | Replace the channel grid |
| `GET` | `/api/v1/notifications/phone` | Phone provider and subscribe URL |
| `PUT` | `/api/v1/notifications/phone/token` | Register a phone token |
| `DELETE` | `/api/v1/notifications/phone/token` | Forget a phone token |

## Query

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/query/schema` | Tables and columns the caller may query. Requires Run SQL queries. Secret columns and sensitive tables are left out. Does not accept SQL |
| `POST` | `/api/v1/query` | Run one read-only SQL command — `{sql}`. Requires Run SQL queries. Returns `{columns, rows, omitted, truncated}`. `omitted` is true when the caller is not an Owner and the database holds any row they may not see, worked out from table row counts before the command runs. It does not depend on the command, so it cannot be used to test a hidden value, and it does not name a hidden project or count hidden rows. `truncated` is true when a configured row maximum cut the visible listing. A write, a second command, or a secret column is refused with no rows. A one-off command is not stored. Saved home-widget SQL is stored encrypted ([Home page widgets](../adr/home-page-widgets.md)) |
| `GET` | `/api/v1/widgets` | The signed-in person's home widgets, including decrypted SQL for that owner. Inbox widgets are seeded once if they have not been |
| `POST` | `/api/v1/widgets` | Create a widget — `{widget_type, title?, sql?, row_limit?, refresh_seconds?, layout?}`. SQL Query Table, Pie Chart, Bar Chart, and Line Chart require Run SQL queries and a command. An inbox type does not, and a person may own at most one of each inbox type |
| `PUT` | `/api/v1/widgets/order` | Replace the signed-in person's widget order — `{ids}` |
| `GET` | `/api/v1/widgets/{widget_id}` | Read one of the signed-in person's widgets |
| `PATCH` | `/api/v1/widgets/{widget_id}` | Change title, SQL, row limit, refresh, layout, or position |
| `DELETE` | `/api/v1/widgets/{widget_id}` | Delete one of the signed-in person's widgets |

## Errors

Missing resources return 404 and request-shape failures return FastAPI's standard 422. Domain rule violations return 409 with a coded body ([ADR 010](../adr/versioned-json-api.md)):

```json
{
  "detail": {
    "code": "dependency.cycle",
    "message": "KEEL-12 already blocks SITE-4 through an existing chain.",
    "context": { "source_id": 41, "target_id": 88 }
  }
}
```

Codes are stable and append-only; a new rule gets a new code rather than reusing one.

| Code | Status | Raised when |
| --- | --- | --- |
| `project.duplicate_key` | 409 | A project key is already taken |
| `project.invalid_key` | 422 | A project key is not two to ten letters and digits starting with a letter |
| `project.invalid_name` | 422 | A project name is blank |
| `issue.invalid` | 422 | An issue title is blank, or a create key is the wrong shape |
| `issue.duplicate_submit` | 409 | A create key already belongs to another project or reporter |
| `issue.invalid_parent_type` | 409 | The parent's type is illegal for the child's type |
| `issue.invalid_parent` | 409 | The parent is in a different project |
| `issue.parent_cycle` | 409 | The assignment would make an issue its own ancestor |
| `issue.has_children` | 409 | Deleting an issue that still has children |
| `issue.invalid_duration` | 422 | Effort shorthand could not be parsed |
| `comment.invalid` | 422 | A comment body is blank |
| `sprint.already_active` | 409 | Starting a sprint while another is active in the project |
| `sprint.invalid_transition` | 409 | A state change other than planned to active or active to completed |
| `sprint.project_mismatch` | 409 | Scheduling an issue into another project's sprint |
| `sprint.invalid` | 422 | A sprint name is blank or its dates are out of order |
| `series.invalid` | 422 | A series recipe could not be saved |
| `series.stopped` | 409 | Stop is no longer a series state; delete the series instead |
| `project.invalid_cadence` | 422 | Auto-sprint is set to every N days without a positive N, or to an unknown cadence |
| `note.invalid` | 422 | A note section or page title is blank |
| `dependency.cycle` | 409 | A `blocks` link would close a cycle |
| `dependency.self_link` | 409 | Source and target are the same issue |
| `dependency.duplicate` | 409 | An identical link already exists |
| `user.in_use` | 409 | Deleting a user still referenced anywhere |
| `user.self` | 409 | Deleting the signed-in user |
| `user.duplicate_name` | 409 | A display name is already taken |
| `user.duplicate_username` | 409 | A username is already taken |
| `user.invalid_name` | 422 | A display name is blank or over 100 characters |
| `user.invalid_username` | 422 | A username is blank, over 100 characters, or contains a control character |
| `user.invalid_email` | 422 | An email address is missing, too long, or not shaped like `name@example.com` |
| `user.email_taken` | 422 | That email address is already used |
| `user.invalid_profile_name` | 422 | A first or last name is over 100 characters or contains a control character |
| `user.invalid_date_of_birth` | 422 | A date of birth is not a calendar date, or it is in the future |
| `user.invalid_password` | 422 | A password is missing, too short, too long, or matches the username |
| `user.password_mismatch` | 422 | The two new passwords differ |
| `user.current_password` | 422 | The current password is wrong |
| `user.invalid_token_label` | 422 | A token label is blank or over 100 characters |
| `query.not_read_only` | 409 | The query call was not one read-only command |
| `query.multiple_statements` | 409 | The query call contained more than one command |
| `query.secret_column` | 409 | The query asked for a password hash, API token, or session cookie |
| `query.timeout` | 409 | The query exceeded the configured time maximum |
| `query.invalid` | 409 | The query could not be run |

## Form routes

Non-JavaScript fallbacks post to `/web` routes that redirect rather than returning JSON, since a browser form cannot consume a JSON response ([ADR 009](../adr/server-rendered-jinja2.md)). They accept form encoding, call the same services, and redirect to the originating page; on a domain error they redirect to that page with the message in an `error` query parameter, so a refresh never resubmits.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/login` | Username and password. Public |
| `POST` | `/login` | Sign in and set the `keel_session` cookie |
| `GET`/`POST` | `/forgot-password` | Public. Ask for a reset link by username. The page shows one notice |
| `GET`/`POST` | `/forgot-username` | Public. Ask for the username by email. The page shows one notice |
| `GET`/`POST` | `/reset-password` | Public. Choose a new password from the link. Success signs the browser in |
| `POST` | `/logout` | End the session |
| `POST` | `/web/profile` | Update your display name, username, required email, and optional first name, last name, and date of birth |
| `POST` | `/web/profile/password` | Change your password |
| `POST` | `/web/profile/tokens` | Create an API token; the secret is shown once on the next profile view |
| `POST` | `/web/profile/tokens/{token_id}/revoke` | Revoke one of your tokens |
| `POST` | `/web/nav` | Set the `keel_nav` cookie (section keys, dotted) from a dragged order |
| `POST` | `/web/nav/move` | Swap one visible section with its neighbour (no-JavaScript) |
| `POST` | `/web/inbox` | Set the `keel_inbox` cookie (collapsed home section keys, dotted) |
| `POST` | `/web/issue-panels` | Set the `keel_issue_panels` cookie (collapsed issue panel keys, dotted) |
| `POST` | `/web/notes/sections/folded` | Set the `keel_notes_folded` cookie (collapsed note section ids, dotted) |
| `POST` | `/web/issues` | The Create page |
| `POST` | `/web/issues/{issue_id}/status` | The board's fallback status change, and the issue page |
| `POST` | `/web/issues/{issue_id}/title` | The issue page's title |
| `POST` | `/web/issues/{issue_id}/type` | The issue page's type |
| `POST` | `/web/issues/{issue_id}/priority` | The issue page's priority |
| `POST` | `/web/issues/{issue_id}/impact` | The issue page's impact |
| `POST` | `/web/issues/{issue_id}/risk-assessment` | The issue page's risk assessment |
| `POST` | `/web/issues/{issue_id}/approver` | The issue page's approver |
| `POST` | `/web/issues/{issue_id}/description` | The issue page's description |
| `POST` | `/web/issues/{issue_id}/definition-of-done` | The issue page's definition of done |
| `POST` | `/web/issues/{issue_id}/location` | The issue page's location |
| `POST` | `/web/issues/{issue_id}/target-release` | The issue page's target release |
| `POST` | `/web/issues/{issue_id}/parent` | The issue page's parent |
| `POST` | `/web/issues/{issue_id}/children` | Create a child Story or Subtask from the issue page |
| `POST` | `/web/issues/{issue_id}/sprint` | Schedule or unschedule an issue |
| `POST` | `/web/projects/{project_id}/sprints` | Create a sprint |
| `POST` | `/web/sprints/{sprint_id}/update` | Update name, goal, or dates |
| `POST` | `/web/sprints/{sprint_id}/delete` | Delete a sprint; its issues return to the backlog |
| `POST` | `/web/sprints/{sprint_id}/start` | Start a sprint |
| `POST` | `/web/sprints/{sprint_id}/complete` | Complete a sprint |
| `POST` | `/web/projects/{project_id}/schedules` | Create a repeating series |
| `POST` | `/web/schedules/{series_id}/update` | Save the recipe |
| `POST` | `/web/schedules/{series_id}/pause` | Pause |
| `POST` | `/web/schedules/{series_id}/resume` | Resume |
| `POST` | `/web/schedules/{series_id}/delete` | Delete the recipe; existing issues remain |
| `POST` | `/web/issues/{issue_id}/repeat` | Make this issue the first occurrence of a series |
| `POST` | `/web/issues/{issue_id}/series` | Outlook-scoped recipe edit from the issue page |
| `POST` | `/web/issues/{issue_id}/dependencies` | Add a blocks, blocked-by, or relates-to link |
| `POST` | `/web/dependencies/{dependency_id}/delete` | Remove a link |
| `POST` | `/web/issues/{issue_id}/estimate` | The issue page's estimate |
| `POST` | `/web/issues/{issue_id}/remaining` | The issue page's remaining time |
| `POST` | `/web/issues/{issue_id}/spent` | The issue page's time spent |
| `POST` | `/web/issues/{issue_id}/points` | The issue page's story points |
| `POST` | `/web/issues/{issue_id}/business-value` | The issue page's business value |
| `POST` | `/web/issues/{issue_id}/planned-value` | The issue page's planned value |
| `POST` | `/web/issues/{issue_id}/earned-value` | The issue page's earned value |
| `POST` | `/web/issues/{issue_id}/actual-cost` | The issue page's actual cost |
| `POST` | `/web/issues/{issue_id}/comments` | Add a comment |
| `POST` | `/web/comments/{comment_id}/delete` | Remove a comment |
| `POST` | `/web/notifications/delete-all` | Delete every notice for the signed-in person |
| `POST` | `/web/notifications/{notice_id}/delete` | Delete one notice |

Ordinary creation and editing forms post to the resource's own web route and are listed in the [UI design](ui.md).

## Related documents

* [ADR 010: One versioned JSON API with coded domain errors](../adr/versioned-json-api.md)
* [ADR 011: Ambient identity without authentication](../adr/ambient-identity.md)
* [ADR 012: Issue realization](../adr/issue-realization.md)
* [ADR 014: Cross-project dependencies and cycle detection](../adr/cross-project-dependencies.md)
* [Data model](data-model.md)
* [UI design](ui.md)
* [Module layout](module-layout.md)
