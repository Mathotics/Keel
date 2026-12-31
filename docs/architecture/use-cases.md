# Use cases

Goal-level journeys for the v1 features. All journeys are performed by the **owner** or a **collaborator** — in v1 they have the same abilities (see [context](context.md)). Terms are defined in the [glossary](glossary.md).

## Home

* **Start the day.** A user opens `/` or the home icon and sees work assigned to them across projects. Time-sensitive lists come first — Now (started, due or overdue, or In Progress), then due today or overdue, then due later this week, then due later this month, then starting or started — followed by everything unfinished on them, what is blocked, what sits in an active sprint (including closed items in that commitment), repeating copies waiting this cycle, and assigned issues that became Done today. The same issue may appear in more than one list. Status can be changed from a row. With more than one project, Projects remains a directory rather than the starting point ([ADR 022](../adr/personal-work-inbox.md), [Now on the home inbox](../adr/now-home-panel.md), [Due this week and due this month as separate home panels](../adr/due-this-week-and-due-this-month-home-panels.md), [Completed today on the home inbox](../adr/completed-today-home-panel.md)).
* **Fold a home list.** A user minimizes a section they are not working through; the heading and how many rows it holds stay visible, and the choice survives a reload or a status change on this page ([Collapsible home inbox sections](../adr/collapsible-home-inbox-sections.md)).
* **Arrange the home page.** A user deletes a widget, adds a missing inbox widget back, or moves a card up or down. After the widget script has run, they drag a heading instead of using Up and Down. Empty inbox widgets stay on the page. The layout follows the signed-in person. The phone app Home screen uses that same widget list, without Up, Down, or resize controls ([Home page widgets](../adr/home-page-widgets.md)).
* **Keep a home widget.** A user who holds Run SQL queries adds a SQL Query Table or a pie, bar, or line chart to Home, edits its command, refreshes the rows, reorders or resizes the card, and deletes it. The widgets follow that signed-in person. The phone app can keep those widgets too, and reorder or resize stays on the website ([Home page widgets](../adr/home-page-widgets.md)).
* **Switch who I am.** Changing the picker reloads `/` for that person; unassigned work never appears there. The collapsed headings stay as this browser last left them.

## Calendar

* **See the month, the week, or the day.** A user opens Calendar and sees issues assigned to them, across projects, on the days they cover, including Done and Cancelled. Inside a project, Calendar shows that project's dated issues, whoever they are assigned to. The status filter is what leaves Done or Cancelled off. A bar runs from the start day through the due day. On a week or a day, the same bar follows the hours between the start time and the due time. Month, Week, and Day, and Previous, Next, and the date dropdowns, stay on the same view. Choosing a bar opens the issue ([Calendar of assigned work](../adr/month-calendar.md)).

## Gantt

* **Compare how long work runs.** A user opens Gantt and sees one row per dated issue assigned to them, across projects, including Done and Cancelled. Inside a project, Gantt shows that project's dated issues, whoever they are assigned to. A bar runs from the start day through the due day. Month is one column per day. Quarter is one column per week. Year is one column per month. A child sits under its parent when that parent is also on the page. When both issues of a dependency are on the page, a solid arrow shows that one blocks the other and a dashed line shows that they relate. Month, Quarter, Year, Previous, Next, and the date dropdowns stay on the same chart. Choosing a row or a bar opens the issue. The phone app opens the same chart from its menu ([Gantt chart](../adr/gantt-chart.md)).

## Work breakdown

* **See how the work decomposes.** A user opens WBS and sees the issues assigned to them, across projects, including Done and Cancelled, each project above its tree. Inside a project, WBS shows that project's issues, whoever they are assigned to. Parent puts a child under its parent. Series shows each schedule recipe. Sprint, Label, and Assignee group the same issues. Outline and Chart show the same tree. A Show form picks the facts on each node, including effort and cost rolled up from the issues on the page. Choosing an issue opens it, and choosing a recipe opens that schedule. The phone app opens the same chart from its menu ([Work breakdown structure](../adr/wbs-chart.md)).

## Projects

* **Create a project.** A user creates a named project to hold a body of work. Issues, boards, sprints, and the backlog all live inside a project. Multiple projects can exist side by side.
* **Switch project.** A user moves between projects; each has its own issues, board, sprints, and backlog.
* **Read a project homepage.** A user opens a project and reads its README. A person who can change project settings edits that README with the shared Markdown editor. Issues stay on Board, Backlog, and the other project pages ([Project README homepage](../adr/project-readme.md)).
* **Keep project notes.** A user opens Notes from the project page, reads sections and pages, and a person who can edit notes writes a page with the shared Markdown editor ([Project notes](../adr/project-notes.md)).

## Epics, Stories, Subtasks

* **Group work under an Epic.** A user creates an Epic to represent a large body of work, files Stories from that Epic, and sees its child Stories and rolled-up progress.
* **Write a Story.** A user creates a Story (optionally under an Epic), gives it a description, assigns it to a person, sets a priority and a time estimate, and moves it through statuses.
* **Say what Done means.** A user writes an issue's definition of done in its own panel beneath Description, so the next reader knows which criteria to check before moving it to *Done*. Nothing enforces it ([Issue definition of done](../adr/issue-definition-of-done.md)).
* **Record where it happens.** A user sets an optional location on an issue. It stays blank until they name a place, and they can change it later from the issue page or the phone ([Issue location](../adr/issue-location.md)).
* **Record the target release.** A user sets an optional target release on an issue. It stays blank until they name a release, and they can change it later from the issue page or the phone ([Issue target release](../adr/issue-target-release.md)).
* **Record the business value.** A user sets an optional business value on an issue. It stays unset until they enter a whole number, and they can change it later from the issue page or the phone ([Issue business value](../adr/issue-business-value.md)).
* **Record the impact.** A user sets an optional impact on an issue. It stays unset until they pick Critical, High, Medium, or Low, and they can change it later from the issue page or the phone ([Issue impact](../adr/issue-impact.md)).
* **Record the risk assessment.** A user sets an optional risk assessment on an issue. It stays unset until they pick Critical, High, Medium, or Low, and they can change it later from the issue page or the phone ([Issue risk assessment](../adr/issue-risk-assessment.md)).
* **Name an approver.** A user names an optional approver on an issue. It stays unset until they pick a person, and they can change it later from the issue page or the phone. Naming someone does not send the issue for approval ([Issue approver](../adr/issue-approver.md)).
* **File an issue quickly.** A user opens Create from the menu, picks a project and type, types a title, and lands on the new issue to fill in the rest. A double click or a repeated post of that form still files one issue ([One create per submit](../adr/one-create-per-submit.md)).
* **Find work by name.** A user types an issue key, a title, or other text in the menu and jumps to that item, or sees a short list of matches, without scanning the board.
* **Break a Story into Subtasks.** A user creates Subtasks from the Story's page; Subtask progress and time estimates roll up to the parent Story.

## Backlog

* **Review the backlog.** A user views all of a project's unscheduled, unfinished work as one list in the order it was created. There is no manual ordering — see [ADR 013](../adr/planning-realization.md), which amends [ADR 005](../adr/boards-sprints-and-backlog.md).
* **Refine an item.** A user opens a backlog item to edit its description, definition of done, location, target release, estimate, assignee, or parent.

## Sprints

* **Plan a sprint.** A user creates a time-boxed sprint and pulls backlog items into it. Sprint menus list the active sprint and planned sprints, and leave completed sprints out of that list ([Sprint assignment choices](../adr/sprint-assignment-choices.md)).
* **Start a sprint.** A user starts the sprint; its issues become the active committed work. Only one sprint per project may be active at a time.
* **Complete a sprint.** A user completes the sprint; unfinished issues move into the next planned sprint, or return to the backlog if there is none.
* **Run sprints on a cadence.** A user turns on auto-sprint for a project (weekly, every two weeks, monthly, or every N days) and may keep the next N sprints planned in advance. Keel keeps one sprint active, completing the current window after its last day and starting the next planned sprint — or creating one when none is planned ([ADR 019](../adr/auto-sprint-cadence.md), [Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)).

## Repeating work

* **Schedule a repeating job.** A user opens New series on the project Schedules page (type, priority, default title and description, cadence, when to spawn, which date picks the sprint). Copies appear as ordinary issues at that rank.
* **Make an existing issue repeating.** A user opens Make this repeating on the issue; the recipe is an overlay, not a panel on the page. That issue becomes the first occurrence ([ADR 024](../adr/ADR-024.md)).
* **Work this occurrence.** A user edits this month's copy without changing last month's notes. Recipe edits open in the same overlay and ask this occurrence, this and all future, or the entire series.
* **Skip or abandon a cycle.** A user deletes this issue so that date does not come back, or marks it Cancelled so the record stays and the next copy can still appear.

## Kanban board

* **Work the board.** A user views a project's issues as cards in columns drawn from the shared workflow statuses.
* **Work every project at once.** A user opens Board from Home (or any page with no current project) and sees current cards from every project on `/board`. Project, type, assignee, sprint, label, start, and due filters narrow the mix. From an issue or project page, Board still opens that project's board ([ADR 032](../adr/ADR-032.md)).
* **Leave a finished sprint.** When a sprint is completed, that sprint no longer appears on the Kanban. Done and Cancelled issues that stayed on it are omitted from both boards. The Sprints page still lists them ([Completed sprints off the board](../adr/completed-sprints-off-the-board.md)).
* **See a card's parent.** A user looking at a Story or Subtask sees **Parent {key}** when that issue has a parent, and can open the parent from the card. Epic, Story, and Subtask are colored distinctly wherever type is shown ([ADR 027](../adr/ADR-027.md)).
* **Filter the board.** A user restricts the board to chosen issue types, to a chosen assignee including unassigned, and to a chosen sprint including unscheduled.
* **Fold the board filters.** A user minimizes the filter bar. The Filters heading stays, and this browser remembers the choice on a project board and on `/board`. Scrolling the cards carries the filter bar off the pane; each column's status heading stays in view ([Collapsible board filters](../adr/collapsible-board-filters.md)).
* **Separate the board by sprint.** A user stacks a row of columns per sprint so cards sit with the sprint they belong to. The board opens this way by default; the user can turn it off to see one shared row of columns. On the master board those rows are named with the project key, and dropping a card onto another project's row is refused.
* **Fold a sprint row.** A user minimizes a sprint on the board, or removes it until they add it back. The heading and how many cards it holds stay visible while it is only minimized. This browser remembers the choice. One shared row of columns still shows every card the filters allow ([Collapsible board sprint lanes](../adr/collapsible-board-sprint-lanes.md)).
* **Advance an issue.** A user moves a card from one column to the next, which changes the issue's status. Columns in a row reach the bottom of the tallest column, so a card low in one column can drop on a shorter column without scrolling up. Scrolling the cards leaves each column's status heading in view ([Board columns fill the row](../adr/board-columns-fill-the-row.md)).

## Ticket dependencies

* **Link issues.** A user records that one issue *blocks* another, or that two issues merely *relate*. The two issues may be in different projects — see [ADR 014](../adr/cross-project-dependencies.md).
* **See what is blocked.** A user views an issue and sees what it is waiting on and what is waiting on it, and spots unresolved blockers at a glance from a marker on board cards and backlog rows.
* **Avoid contradictions.** When a user tries to create a *blocks* link that would form a cycle, the system refuses it.

## Comments

* **Discuss an issue.** A user adds comments to an issue to capture notes, decisions, and context over time, and reads the existing thread. Descriptions, definitions of done, and comments may use Markdown; the issue page renders it ([ADR 017](../adr/markdown-descriptions-and-comments.md)).

## Issue page

* **Fold a panel.** A user minimizes Description, Definition of Done, Children, Dependencies, History, or Comments. The heading stays, list panels keep their counts, and this browser remembers the closed set across issues ([Foldable issue panels](../adr/foldable-issue-panels.md)).

## Issue history

* **See how an issue got here.** A user opens an issue and reads a short trail of status, assignee, sprint, estimate, remaining, time spent, story points, business value, due date, parent, type, title, description, definition of done, location, target release, impact, and risk assessment changes — who, when, from → to — without relying on comments ([ADR 025](../adr/ADR-025.md), [Issue definition of done](../adr/issue-definition-of-done.md), [Issue location](../adr/issue-location.md), [Issue target release](../adr/issue-target-release.md), [Issue business value](../adr/issue-business-value.md), [Issue impact](../adr/issue-impact.md), [Issue risk assessment](../adr/issue-risk-assessment.md)).

## Time estimates

* **Estimate effort.** A user sets an estimated time on an issue, records time spent, and updates the time remaining as work progresses.
* **See rolled-up effort.** A user views a Story or Epic and sees estimated time, time spent, and remaining time aggregated from its children.

## Cost

* **Record cost.** A user sets an optional planned value, earned value, and actual cost on an issue, in the project's currency, and clears any of them.
* **See earned value.** A user views a Story or Epic and sees those amounts summed with its children, plus budget at completion, estimate at completion, and the schedule and cost performance indexes calculated from the sums ([Cost estimation](../adr/cost-estimation.md)).

## Related documents

* [Context](context.md)
* [Domain model](domain-model.md)
* [Capabilities](capabilities.md)
* [v1 scope](v1-scope.md)
* [UI design](../design/ui.md)
* [API reference](../design/api.md)
* [ADR 027: Parent key on Kanban cards and type colors](../adr/ADR-027.md)
* [ADR 032: Master board across all projects](../adr/ADR-032.md)
* [Completed sprints off the board](../adr/completed-sprints-off-the-board.md)
* [Collapsible home inbox sections](../adr/collapsible-home-inbox-sections.md)
* [Collapsible board sprint lanes](../adr/collapsible-board-sprint-lanes.md)
* [Completed today on the home inbox](../adr/completed-today-home-panel.md)
* [Now on the home inbox](../adr/now-home-panel.md)
