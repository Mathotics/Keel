# Work breakdown structure

* **Status:** Accepted
* **Date:** 2026-12-09

## Background

Issues already form a tree. An epic has no parent, a story may sit under an epic, and a subtask sits under a story ([ADR 003](unified-issue-model.md)). Gantt indents a child under its parent, but only for dated issues, and the row is a bar on a timeline ([Gantt chart](gantt-chart.md)). That answers how long work runs. It does not show the scope of a project as a breakdown, and it leaves out issues that have no start and no due date.

A series recipe is a second parent tree. It is a template for issues that do not exist yet, and the schedule page already edits it. Dependencies are a graph, not a breakdown, and Gantt already draws them. Sprint, label, and assignee group the same issues without using the parent link.

## Problem Statement

There is no page where the issue tree is the subject. A person who wants to see how a project decomposes into epics, stories, and subtasks has to open issues one at a time, and the numbers that roll up the tree are only on the issue page.

## Objective(s)

- Open a work breakdown of the signed-in person's assigned issues, across projects.
- Open a project's breakdown and see every issue in that project.
- See a child under its parent, with an outline number.
- Choose which facts appear on each node.
- Choose the breakdown: the issue parent tree, the series recipe tree, or the same issues grouped by sprint, label, or assignee.
- Read the same tree as an outline or as a box chart.
- Open an issue from its node.
- Use the same chart in the phone app.

## Scope and Deliverables

### In-Scope

- A WBS link in the top bar. It opens `/wbs` when the page has no current project, and `/projects/{key}/wbs` when it does.
- On `/wbs`, issues assigned to the signed-in user, in any project they can view, including Done and Cancelled. Each project is the root of its own tree.
- On `/projects/{key}/wbs`, every issue in that project, whoever it is assigned to, including Done and Cancelled.
- Outline numbers from sibling order. Siblings run by issue number. A parent comes before its children.
- A child under its parent when that parent is also in the set. Otherwise the issue starts a branch of its own.
- A breakdown choice: Parent, Series, Sprint, Label, and Assignee. Parent is the issue tree. Series is each schedule's recipe, with items under their parent item. Sprint, Label, and Assignee put the same issues into one group each, and an issue is a leaf. An issue with several labels appears under each label. Unscheduled, unlabeled, and unassigned issues sit in their own group. The choice is in the address, so it works without JavaScript.
- Outline and Chart. Both are in the page. Chart is the box diagram. Outline is the indented tree. Each branch opens and closes without JavaScript. JavaScript adds Expand all, Collapse all, and, on the chart, zoom.
- A Show form: type, status, priority, assignee, sprint, labels, story points, effort, cost, dates, and progress. Type and status start on. The key and the title stay. Effort and cost show the issue's own figures and, when it has children in the set, the rollup of that visible tree. A cancelled descendant's remaining time stays out of the remaining rollup, as it does on the issue. Progress counts descendants in the visible tree.
- The shared filter bar. It only narrows which issues appear. Reset all leaves the layout and the chosen fields.
- The phone app's WBS screen, beside Gantt. Mine is the signed-in user's issues. Choosing a project shows that project's issues. Outline and Chart, and the same fields. A node opens the issue. When the phone cannot reach the server it shows the saved copy. A sprint name that the saved copy does not have is "Scheduled".

### Out-of-Scope

- A work-package record that is not an issue.
- Dependency lines. Those stay on Gantt.
- Editing parent, status, effort, or cost from this page.
- A saved layout other than the address of the page.

### Deliverables

- This ADR as the behavior source of truth for the WBS pages.
- `/wbs`, `/projects/{key}/wbs`, and the WBS link.
- View WBS in the permission catalog, held by the same project roles that can view the gantt. The project page checks it.

## Technical Requirements

* **Must** add WBS to the top bar. It **Must** link to `/wbs` when the page has no current project, and to `/projects/{key}/wbs` when it has one.
* **Must**, on `/wbs`, include an issue assigned to the acting user, including Done and Cancelled, whether or not it has a start or a due date. A project the person cannot view **Must** stay off the page. An unassigned issue **Must** stay off `/wbs`.
* **Must**, on `/projects/{key}/wbs`, include every issue in that project, including Done and Cancelled and issues with no assignee. Issues from other projects **Must** stay off that page.
* **Must** put each project at the root of `/wbs`, in project-key order, and that project's issues under it. A project page **Must Not** repeat the project as a node.
* **Must** list a child under its parent when that parent is in the set. An issue whose parent is not in the set **Must** start a branch of its own. Siblings **Must** run by issue number. The outline number **Must** follow that order, as `1`, `1.1`, `1.1.1`.
* **Must** link an issue node to the issue and a recipe node to that schedule. A project, sprint, label, or assignee node **Must Not** be a link.
* **Must** offer Parent, Series, Sprint, Label, and Assignee on both pages. Parent **Must** be the issue tree above. Series **Must** list each schedule that is not stopped. On `/wbs` a schedule **Must** be included when the reader is the assignee of the recipe or of any of its items, and that schedule **Must** then show its whole item tree. On a project page every such schedule **Must** be included. An item **Must** sit under its parent item. Sprint, Label, and Assignee **Must** use the same issues as Parent and **Must** make each issue a leaf under its group. Unscheduled, unlabeled, and unassigned **Must** be groups of their own, after the named groups. An issue with more than one label **Must** appear under each of those labels. Choosing a breakdown **Must** keep the layout, the chosen fields, and the filters.
* **Must** offer Outline and Chart on both pages. Choosing one **Must** stay on the master chart or the project chart that is already open, and **Must** keep the breakdown. Both **Must** show the same tree. A branch **Must** open and close without JavaScript.
* **May** let JavaScript expand every branch, collapse every branch, and zoom the chart. Those controls **Must** stay hidden until the script has run.
* **Must** let the reader choose type, status, priority, assignee, sprint, labels, story points, effort, cost, dates, and progress. With no choice stored in the address, type and status **Must** be on and the others off. The key and the title **Must** stay. Submitting the form with every box clear **Must** leave only the key and the title.
* **Must**, when effort or cost is on and the node has children in the set, show the issue's own figures and the rollup of the visible tree. Unset values **Must** contribute nothing. A cancelled descendant's remaining time **Must** stay out of the remaining rollup. Progress **Must** count descendants in that same visible tree. A project node **Must** show the rollup of the issues under it and **Must Not** invent its own estimate or cost.
* **Must** show the shared filter bar ([Common filtering](common-filtering.md)). On a project chart it **Must** hide the project filter. Reset all **Must** clear filters and leave the layout, the breakdown, and the chosen fields. Outline and Chart **Must** keep the filters, the breakdown, and the chosen fields. On Series, type, priority, assignee, and label **Must** keep a recipe when any of its nodes matches. Status, sprint, and dates **Must Not** remove a recipe.
* **Must** still show the layout choice, the breakdown choice, and the Show form when nothing matches, with a short note that nothing assigned matches, or that nothing in the project matches. Series uses its own note when no schedule matches.
* **Must** work without JavaScript and on the existing phone-narrow layout ([ADR 018](phone-layout.md)). On a narrow window the chart **Must** scroll sideways.
* **Must Not** drop a Done or Cancelled issue before the status filter runs.
* **Must Not** change parent, status, effort, cost, or any other issue field from either page.
* **Must** offer WBS in the phone app menu, beside Gantt. Mine **Must** be the signed-in user's issues, and the same series rule as `/wbs`. Choosing a project **Must** show that project's issues or schedules. Parent, Series, Sprint, Label, Assignee, Outline, Chart, and the field choice **Must** follow the pages. An issue node **Must** open the issue. When the phone cannot reach the server it **Must** show the saved copy.
* **Must** add View WBS beside View gantt, held by the same project roles, and required by the project page.

## Consequences

* **Good:** A person can read a project's scope as a tree, turn on the figures they want to compare, and open any issue in it.
* **Bad:** On `/wbs` a parent that is not assigned to the reader disappears, so a story can look like the top of a branch. The project page shows the full tree.
* **Bad:** The rollup is the issues on the page. A filter that hides a child changes the parent's total, which will not match the rollup on the issue page. A label group counts an issue again for each label, so the groups can add up to more than the project.
* **Bad:** On `/wbs`, Series shows every item in a recipe once the reader is assigned to any of them, including items assigned to someone else. Status, sprint, and date filters do not remove a recipe.
* **Bad:** Opening an issue from the master chart makes WBS the project chart. Getting back to `/wbs` means leaving the project first. Gantt already works this way.
* **Risk:** A project with hundreds of issues makes a wide chart. The outline, and collapsing a branch, is how that stays readable. Zoom only changes the chart's scale.

## System Design

### Technical Stack and Architecture

This is two pages on the existing server-rendered chrome, the same split as `/gantt` and a project gantt, plus the same chart in the phone app. WBS sits in the top bar beside Gantt. With no project in context it opens `/wbs`. With a project in context it opens that project's chart. No new table. The tree is the parent link already stored on issues. The pages stay server-rendered. View WBS is another project permission beside View gantt. The catalog is seeded on startup.

### UML Diagrams

```mermaid
flowchart TD
  outside[No project in context]
  inside[Project in context]
  master["/wbs"]
  project["/projects/key/wbs"]
  tree[Issue parent tree]
  issue[Open an issue]
  outside --> master --> tree --> issue
  inside --> project --> tree
```

```mermaid
flowchart TD
  assigned{Assigned to the reader?}
  parent{Parent also in the set?}
  under[Child under that parent]
  root[Starts its own branch]
  assigned -->|On /wbs, no| off[Left off the page]
  assigned -->|On /wbs, yes| parent
  assigned -->|Project page| parent
  parent -->|Yes| under
  parent -->|No| root
```

## Supporting Documentation

* [Gantt chart](gantt-chart.md)
* [ADR 003](unified-issue-model.md)
* [Common filtering](common-filtering.md)
* [RBAC catalog](../design/rbac-catalog.md)
