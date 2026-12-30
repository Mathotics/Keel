# ADR 022: Home page as a personal work inbox

* **Status:** Accepted
* **Date:** 2026-10-27

> **Amendment.** [Collapsible home inbox sections](collapsible-home-inbox-sections.md) lets each non-empty section fold behind its heading. The collapsed set is a browser cookie, restored after a reload or a status change on `/`.
>
> **Amendment.** [ADR 030](ADR-030.md) adds a Priority column on inbox rows so rank is visible next to type.
>
> **Amendment.** [ADR 029](ADR-029.md) adds a Starting or started section. Time-sensitive sections render first: Due or overdue, then Due this week, then Due this month, then Starting or started, then Assigned to me.
>
> **Amendment.** [Completed today on the home inbox](completed-today-home-panel.md) adds a section at the bottom for assigned issues that became *Done* today.
>
> **Amendment.** [Due this week and due this month as separate home panels](due-this-week-and-due-this-month-home-panels.md) replaces the combined look-ahead with two sections after Due or overdue: Due this week, then Due this month.
>
> **Amendment.** [Now on the home inbox](now-home-panel.md) adds **Now** as the first section: unfinished assigned issues that have started, are due or overdue, or are *In Progress*.
>
> **Amendment.** [Home page widgets](home-page-widgets.md) turns those lists into default widgets on one Home grid. Membership and overlap stay. Empty-section hiding and the quiet empty home do not: an inbox widget with no rows stays visible.

## Background

Keel's shared chrome already treats `/` as home: the far-left icon in [ADR 001](persistent-top-menu-bar.md) links there, and [UI design](../design/ui.md) keeps `/` as an entry point separate from `/projects`. Until this record, `/` was a temporary redirect to the project list so browsers would not cache a placeholder. The UI design already said that redirect lasts only until `/` has something worth showing, and that with more than one project the project list is a directory, not a starting point.

The acting user is always known in the browser via the picker ([ADR 011](ambient-identity.md)). Issues already carry assignee, due date, workflow status, dependency blockers, sprint membership, and series occurrence dates ([ADR 012](issue-realization.md), [ADR 013](planning-realization.md), [ADR 014](cross-project-dependencies.md), [ADR 021](repeating-work-scheduling-manager.md)).

## Problem Statement

Opening Keel lands on a list of projects. That is the wrong first question once more than one project exists. The owner and collaborators need a starting page that answers what is on them now — assigned to them, due or overdue, blocked, in an active sprint, and repeating copies waiting this cycle — without treating the project directory as the home screen.

## Objective(s)

- Make `/` the day's starting point for the acting user.
- Answer those five questions in one place, across projects.
- Keep `/projects` as a directory people open on purpose.
- Keep the page usable without JavaScript and inside the existing chrome, including a phone-narrow viewport.

## Scope and Deliverables

### In-Scope

* A real HTML page at `/` (no redirect) for the picker user.
* Ten titled sections, in this order: Now; Due or overdue; Due this week; Due this month; Starting or started; Assigned to me; Blocked; In the active sprint; Waiting this cycle; Completed today.
* Status change on each row, returning to `/`.
* Empty-section hiding and a single quiet state when nothing matches.
* Doc updates so the UI map and use cases match this page.

### Out-of-Scope

* Showing unassigned work, or anyone else's issues, on `/`.
* Putting the project list, create-project form, charts, or reporting on `/`.
* Filters, tabs, saved views, query language, or pagination.
* A new "Home" section link in the reorderable nav (the icon remains the entry).
* Notifications or extra overdue chrome beyond listing due/overdue issues.
* Changing board, backlog, sprint, schedule, or issue-detail behavior except that `/` no longer redirects.

### Deliverables

* This ADR as the behavior source of truth.
* The `/` page in the existing server-rendered UI.
* Updates to the UI design and use cases so `/` is described as this inbox.

## Technical Requirements

* **Must** render `/` as a page for the acting user from the picker; **Must Not** redirect `/` to `/projects`.
* **Must** keep `/projects` as the project directory (list and create), reachable from the existing Projects nav item.
* **Must** include in every section only issues whose assignee is the acting user; **Must Not** show unassigned issues on `/`.
* **Must** allow the same issue to appear in more than one section when it matches more than one rule.
* **Must** hide a section entirely when it has no rows.
* **Must** render non-empty sections in this order: Now; Due or overdue; Due this week; Due this month; Starting or started; Assigned to me; Blocked; In the active sprint; Waiting this cycle; Completed today.
* **Must**, when every section is empty, show one quiet message and no section headings; if there are also no projects, that message **Must** include a link to `/projects`.
* **Must** list under **Assigned to me** every unfinished issue assigned to the acting user, across all projects.
* **Must** list under **Due or overdue** those unfinished assigned issues whose `due_at` calendar date is the local today or earlier; **Must Not** list issues due after local today, or issues with no due date, in this section. "Today" is the server's local calendar date, not the UTC date, so an evening in a US timezone does not pull in tomorrow's work.
* **Must** list under **Due this week** unfinished assigned issues whose `due_at` calendar date is after local today and on or before seven days later, and under **Due this month** those whose calendar date is after that seventh day and on or before the last day of the current month. The same issue **Must Not** appear in both ([Due this week and due this month as separate home panels](due-this-week-and-due-this-month-home-panels.md)).
* **Must** list under **Blocked** unfinished assigned issues whose status is Blocked, or that have unresolved blockers, or both.
* **Must** list under **In the active sprint** every issue assigned to the acting user whose sprint is currently active in its project, including *Done* and *Cancelled*.
* **Must** list under **Waiting this cycle** unfinished spawned series copies assigned to the acting user whose `occurrence_on` is today or earlier; **Must Not** list future look-ahead copies in this section.
* **Must** list under **Now** unfinished assigned issues that are due or overdue, whose start calendar date is today or earlier, or whose status is *In Progress*. The same issue appears there once ([Now on the home inbox](now-home-panel.md)).
* **Must Not** list *Done* or *Cancelled* issues in Now, Assigned, Due or overdue, Due this week, Due this month, Blocked, or Waiting this cycle.
* **Must** list under **Completed today** assigned issues whose current status is *Done* and whose latest move to *Done* (or created-as-*Done*) falls on the local today; **Must Not** list *Cancelled* there ([Completed today on the home inbox](completed-today-home-panel.md)).
* **Must** show each row as a table in the existing list style: issue key (link to the issue), type, priority, title, project, and a status control; **Must** show the unresolved-blocker marker when that count is non-zero.
* **Must** include a status select and Move control on each row that posts to the existing issue status action and returns to `/`.
* **May** autosubmit that status control once the existing picker script has run, hiding Move as the no-JavaScript fallback (same pattern as other list forms).
* **Must** re-render `/` after a status change so membership updates; **Must** show a refused change with the usual page error, not a JSON body.
* **Must** mix issues from every project in each section, with the project key visible on the row.
* **Must** keep the existing top bar, footer, home icon, Find, and picker; Find on `/` **Must Not** scope to a project.
* **Must** work without JavaScript; on a phone-narrow viewport **Must** use the existing swipeable table treatment ([ADR 018](phone-layout.md)).
* **Must Not** add a reorderable Home nav item, filters, or pagination on this page.
* **Must Not** create, edit, or delete projects, series recipes, or issue fields other than status from `/`.

## Consequences

* **Good:** Opening the app answers "what is on me?" instead of "which project exists?" The home icon finally lands on a page. `/projects` can stay a directory.
* **Good:** Now sits first, then Due or overdue, Due this week, Due this month, and Starting or started, so work already in motion is visible before the full assigned list.
* **Good:** Overlapping sections make an issue that is both overdue and blocked visible in both places without inventing a priority rank.
* **Bad:** Assigned to me will repeat issues that also sit in other sections, so a busy user sees the same key more than once.
* **Bad:** Closed items appear in the active-sprint section and, when *Done* today, in Completed today, so `/` is not a single consistent "open work" list.
* **Risk:** "Due today" by calendar date can still show an issue after its clock time has passed; users who think in timestamps may call that overdue. Accepted to avoid the section churning through the afternoon.
* **Risk:** Local `date.today()` follows the server's timezone. If the app host is UTC while people enter datetime-local values in another zone, membership can still disagree with the wall calendar they used. Accepted while Keel has no per-user timezone.
* **Risk:** Waiting this cycle uses `occurrence_on`, not due date or sprint overlap, so an unscheduled copy due later this week can appear here while a future look-ahead copy with a due date does not.

## System Design

### Technical Stack and Architecture

This feature only changes what `/` shows inside the existing Jinja2 chrome ([ADR 009](server-rendered-jinja2.md)). Entry points: the home icon, typing `/`, and the picker returning to the current path. It reads the acting user, issues, sprints, dependency blocker counts, and series occurrence dates already used by the board, backlog, issue page, and schedules. Status changes reuse `/web/issues/{id}/status`. Query shape, caching, and any JSON inbox API are leftovers for `/blueprint` if that work is requested; they are not required to describe the page.

### UML Diagrams

User flow and page states are recorded with the journeys in this ADR.

```mermaid
stateDiagram-v2
  [*] --> LoadingPage: GET slash
  LoadingPage --> Quiet: no matching issues
  LoadingPage --> ShowingSections: at least one row
  Quiet --> QuietNoProjects: zero projects
  ShowingSections --> ShowingSections: hide empty sections
  ShowingSections --> ShowingSections: POST status stay on slash
  ShowingSections --> Quiet: last matching issue left
  Quiet --> ShowingSections: picker or status brings rows back
```

```mermaid
flowchart TD
  openHome[Open slash or home icon]
  picker[Acting user from picker]
  anyRows{Any matching issues?}
  quiet[One quiet message]
  noProjects{Any projects?}
  linkProjects[Quiet message plus link to Projects]
  showSections[Show only non-empty sections]
  overlap[Same issue may appear in more than one section]
  act[Open issue or change status]
  refresh[Stay on slash and refresh lists]
  openHome --> picker
  picker --> anyRows
  anyRows -->|no| quiet
  quiet --> noProjects
  noProjects -->|none| linkProjects
  anyRows -->|yes| showSections
  showSections --> overlap
  overlap --> act
  act --> refresh
```

## Supporting Documentation

* [UI design](../design/ui.md)
* [Use cases](../architecture/use-cases.md)
* [ADR 001: Persistent top menu bar](persistent-top-menu-bar.md)
* [ADR 011: Ambient identity without authentication](ambient-identity.md)
* [ADR 013: Planning realization](planning-realization.md)
* [ADR 014: Cross-project dependencies and cycle detection](cross-project-dependencies.md)
* [ADR 018: Phone layout of the existing site](phone-layout.md)
* [ADR 021: Repeating work via Scheduling Manager](repeating-work-scheduling-manager.md)
* [Collapsible home inbox sections](collapsible-home-inbox-sections.md)
* [Completed today on the home inbox](completed-today-home-panel.md)
* [Due this week and due this month as separate home panels](due-this-week-and-due-this-month-home-panels.md)
* [Now on the home inbox](now-home-panel.md)
