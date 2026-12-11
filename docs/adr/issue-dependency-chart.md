# Issue dependency chart

* **Status:** Accepted
* **Date:** 2026-12-11

## Background

Issues already form a parent tree, and a separate graph records that one issue blocks another or relates to it ([Ticket dependencies](ticket-dependencies.md), [Cross-project dependencies](cross-project-dependencies.md)). Gantt draws a blocks arrow and a relates-to line, but only between dated issues that are rows on that page ([Gantt chart](gantt-chart.md)). The work breakdown shows the parent tree and leaves dependency lines out ([Work breakdown structure](wbs-chart.md)).

## Problem Statement

There is no page whose subject is how issues relate. A parent link and a dependency are different facts, and reading them means opening issues one at a time, or reading only the dated slice that Gantt happens to show.

## Objective(s)

- Open one chart and see the issues, the parent links among them, and the dependency links among them.
- See which issue contains which, which issue blocks which, and which issues merely relate.
- Open an issue from its box.
- Use the same chart for the signed-in person's assigned issues and for one project.
- Use the same chart in the phone app.

## Scope and Deliverables

### In-Scope

- A Dependencies link in the Charts menu. It opens `/links` when the page has no current project, and `/projects/{key}/links` when it does.
- On `/links`, issues assigned to the signed-in user, across projects they can view, including Done and Cancelled.
- On `/projects/{key}/links`, every issue in that project, including Done and Cancelled.
- A box for each issue, under its parent when that parent is also on the chart. Otherwise the issue starts its own tree. Roots and siblings run by project key, then issue number.
- A gray line from a parent to its child. An arrow from the blocking issue to the one it blocks. A dashed line for relates-to, with no arrow.
- Each of those links written as a sentence under the chart.
- The shared filter bar. It only narrows which issues appear. A link is drawn only when both issues remain.
- The phone app's Dependencies screen, inside Charts with Gantt and WBS. Mine is the signed-in user's issues. Choosing a project shows that project's issues. A box opens the issue. When the phone cannot reach the server it shows the saved parent links and waits to draw dependency lines.

### Out-of-Scope

- Adding or removing a parent or a dependency from this chart.
- Editing any issue field from this chart.
- A dependency whose other issue is not on the chart.
- Series recipes. This chart is issues, not schedule templates.
- A saved layout other than the address of the page.

### Deliverables

- This ADR as the behavior source of truth for the dependency chart.
- `/links`, `/projects/{key}/links`, and the Dependencies link under Charts.
- View dependencies in the permission catalog, held by the same project roles that can view the gantt. The project page checks it.

## Technical Requirements

* **Must** add Dependencies under Charts. It **Must** link to `/links` when the page has no current project, and to `/projects/{key}/links` when it has one.
* **Must**, on `/links`, include an issue assigned to the acting user, including Done and Cancelled. A project the person cannot view **Must** stay off the page. An unassigned issue **Must** stay off `/links`.
* **Must**, on `/projects/{key}/links`, include every issue in that project, including Done and Cancelled and issues with no assignee. Issues from other projects **Must** stay off that page.
* **Must** put a child under its parent when that parent is on the chart. An issue whose parent is not on the chart **Must** start a tree of its own. Roots and siblings **Must** run by project key, then issue number.
* **Must** draw a gray line for a parent link, an arrow for a *blocks* link from the blocking issue to the blocked issue, and a dashed line with no arrow for a *relates-to* link.
* **Must** write each drawn link as text: which issue contains which, which blocks which, and which relates to which.
* **Must** link each box to the issue.
* **Must** show the shared filter bar ([Common filtering](common-filtering.md)). On a project chart it **Must** hide the project filter. Reset all **Must** clear filters and leave the chart. A link whose other issue was filtered off **Must** not be drawn.
* **Must** still show the legend when nothing matches, with a short note that nothing assigned matches, or that nothing in the project matches.
* **Must** work without JavaScript and on the existing phone-narrow layout ([ADR 018](phone-layout.md)). On a narrow window the chart **Must** scroll sideways.
* **Must Not** add or remove a parent or a dependency from either page.
* **Must Not** change an issue field from either page.
* **Must** offer Dependencies in the phone app's Charts menu, with Gantt and WBS, and **Must Not** list it as its own top-level menu row. Mine **Must** be the signed-in user's issues. Choosing a project **Must** show that project's issues. A box **Must** open the issue. When the phone cannot reach the server it **Must** show the saved copy of the parent links and **Must** wait to draw dependency lines.
* **Must** add View dependencies beside View gantt, held by the same project roles, and required by the project page.

## Consequences

* **Good:** A person can see containment and ordering on one chart, including issues that have no dates, and can open any issue on it.
* **Bad:** On `/links` a parent that is not assigned to the reader disappears, so a story can look like the top of a tree. The project page shows the full set.
* **Bad:** A filter that hides one end of a link removes the line, so the chart is the issues that remain, not every relationship those issues have.
* **Risk:** A project with many unrelated issues makes a wide row of trees. The written list under the chart is how a single link stays findable when the picture is wide.

## System Design

### Technical Stack and Architecture

This is two pages on the existing server-rendered chrome, the same split as `/wbs` and a project WBS, plus the same chart in the phone app. Dependencies sits in the Charts menu beside Gantt and WBS. With no project in context it opens `/links`. With a project in context it opens that project's chart. No new table. The tree is the parent link already stored on issues. The lines are the dependency rows already stored. The pages stay server-rendered. View dependencies is another project permission beside View gantt. The catalog is seeded on startup.

The phone draws the same boxes and lines. A blocks line ends in a dot on the blocked issue, because the phone has no arrow marker. The sentence under the chart still names the direction.

### UML Diagrams

```mermaid
flowchart TD
  outside[No project in context]
  inside[Project in context]
  master["/links"]
  project["/projects/key/links"]
  map[Parent lines and dependency lines]
  issue[Open an issue]
  outside --> master --> map --> issue
  inside --> project --> map
```

## Supporting Documentation

* [Ticket dependencies](ticket-dependencies.md)
* [Cross-project dependencies](cross-project-dependencies.md)
* [Gantt chart](gantt-chart.md)
* [Work breakdown structure](wbs-chart.md)
* [Common filtering](common-filtering.md)
