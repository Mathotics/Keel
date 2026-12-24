# Glossary

Short definitions of the domain terms used across the Keel architecture documents, so later docs share one vocabulary. Relationships and behavior for each term are in the [data dictionary](data-dictionary.md). The entities are drawn in the [domain model](domain-model.md).

* **Backlog** — the list of a project's issues that have no sprint assigned and are not closed (*Done* or *Cancelled*), in creation order. A view over the issue pool, not a separate entity, and not manually ordered ([ADR 013](../adr/planning-realization.md)).
* **Blocked** — a workflow status a person sets by hand. Keel never applies it automatically, since dependency-driven status changes are out of scope ([ADR 006](../adr/ticket-dependencies.md)); unresolved blockers surface as a marker instead.
* **Cancelled** — a closed workflow status for work that will not be done. Distinct from *Done*: it leaves the backlog and does not carry over on sprint complete, but it does not clear blockers and does not count as done in parent progress ([ADR 020](../adr/cancelled-status.md)).
* **Board** — a Kanban view of issues as cards in columns drawn from the shared statuses. Each project has one; `/board` is the master view across all projects ([ADR 032](../adr/ADR-032.md)).
* **Board column** — a lane on a board that surfaces the issues currently in one status.
* **Collaborator** — one of up to two trusted people who share a project with the owner; in v1, equal in ability to the owner.
* **Comment** — a note attached to an issue, capturing discussion and context over time.
* **Cost** — optional planned value (PV), earned value (EV), and actual cost (AC) on an issue, stored as cents and rolled up like effort. The project currency, `USD` by default, is the unit shown. Budget at completion, estimate at completion, and the schedule and cost performance indexes are calculated from those totals ([Cost estimation](../adr/cost-estimation.md), [Project currency](../adr/project-currency.md)).
* **Definition of done** — a free-text Markdown field on an issue, Description's twin, naming what has to be true before that issue may move to *Done*. Optional; nothing validates or enforces it ([Issue definition of done](../adr/issue-definition-of-done.md)).
* **Issue history** — an append-only trail on an issue of who changed status, assignee, approver, sprint, estimate, remaining, time spent, story points, business value, due date, parent, type, title, description, definition of done, priority, impact, risk assessment, labels, location, target release, planned value, earned value, or actual cost, from what to what ([ADR 025](../adr/ADR-025.md), [ADR 030](../adr/ADR-030.md), [ADR 031](../adr/ADR-031.md), [Issue definition of done](../adr/issue-definition-of-done.md), [Issue location](../adr/issue-location.md), [Issue target release](../adr/issue-target-release.md), [Issue business value](../adr/issue-business-value.md), [Issue impact](../adr/issue-impact.md), [Issue risk assessment](../adr/issue-risk-assessment.md), [Issue approver](../adr/issue-approver.md), [Cost estimation](../adr/cost-estimation.md)).
* **Location** — an optional short text on an issue naming where the work will happen. Blank until set, at most 300 characters, and shown as typed ([Issue location](../adr/issue-location.md)).
* **Target release** — an optional short text on an issue naming the release the work is aimed at. Blank until set, at most 300 characters, and shown as typed ([Issue target release](../adr/issue-target-release.md)).
* **Business value** — an optional whole-number worth on an issue. Unset until set, never negative, and distinct from story points and cost ([Issue business value](../adr/issue-business-value.md)).
* **Impact** — an optional severity on an issue: *Critical*, *High*, *Medium*, or *Low*. Unset until set, and distinct from Priority ([Issue impact](../adr/issue-impact.md)).
* **Risk assessment** — an optional likelihood on an issue: *Critical*, *High*, *Medium*, or *Low*. Unset until set, and distinct from Impact ([Issue risk assessment](../adr/issue-risk-assessment.md)).
* **Approver** — an optional user named on an issue as the person meant to approve the work. Unset until set. The field stores the person and does not start an approval, change status, or notify anyone ([Issue approver](../adr/issue-approver.md)).
* **Label** — a reusable free-form tag on an issue; the catalog is shared across projects ([ADR 031](../adr/ADR-031.md)).
* **Dependency** — a directed, typed link between two issues; either *blocks* or *relates-to*.
* **Epic** — the top level of the issue hierarchy; groups related Stories.
* **Gantt** — a timeline of dated issues, one row each, with a bar from the start day through the due day. `/gantt` is the signed-in user's issues across projects. `/projects/{key}/gantt` is that project's issues. The phone app opens the same chart from its menu. Month is days, quarter is weeks, and year is months. A child sits under its parent when the parent is on the page. A blocks link between two rows is an arrow, and a relates-to link is a dashed line ([Gantt chart](../adr/gantt-chart.md)).
* **Work breakdown** — a chosen tree, drawn as an outline or a box chart. Parent is the issue parent tree. Series is each schedule's recipe. Sprint, Label, and Assignee group the same issues. `/wbs` is the signed-in user's work across projects, each project above its tree. `/projects/{key}/wbs` is that project's work. The reader chooses which facts appear on a node. The phone app opens the same chart from its menu ([Work breakdown structure](../adr/wbs-chart.md)).
* **Estimated time** — the effort a user expects an issue to take.
* **Time spent** — the effort a user has already put into an issue, stored as whole minutes and rolled up with its children, including cancelled ones.
* **Issue** — the single work entity; typed as an Epic, a Story, or a Subtask.
* **Issue key** — a project's key with the issue's per-project number, such as `KEEL-12`; how an issue is named in the interface and in conversation ([ADR 012](../adr/issue-realization.md)).
* **Priority** — a required rank on every issue: *P1 — Highest* through *P5 — Trivial*, default *P4 — Minor*. A repeating series stores the same rank and copies it onto spawned issues ([ADR 030](../adr/ADR-030.md), [Series recipe priority](../adr/series-recipe-priority.md)).
* **Owner** — the primary user of the tool.
* **Project** — a first-class container that scopes issues, boards, sprints, and a backlog. Multiple projects coexist. The project homepage shows a README, separate from the short description ([Project README homepage](../adr/project-readme.md)). Notes are sections and pages on their own project page ([Project notes](../adr/project-notes.md)).
* **Project key** — a short uppercase identifier for a project, used to prefix its issue numbers.
* **Relates-to** — a non-blocking association between two issues.
* **Blocks** — a dependency asserting that one issue must progress before another; *blocks* links may not form a cycle.
* **Sprint** — a time-boxed set of scheduled issues within a project; moves through *planned*, *active*, and *completed*. At most one sprint per project is active at a time. A project may opt into a cadence so those windows open and close automatically, and may keep upcoming windows planned in advance ([ADR 019](../adr/auto-sprint-cadence.md), [Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)).
* **Series** — a repeating recipe that spawns ordinary issues on a cadence. The recipe is not a board card. It stores priority and labels and copies both onto new issues ([ADR 021](../adr/repeating-work-scheduling-manager.md), [Series recipe priority](../adr/series-recipe-priority.md), [Series recipe labels](../adr/series-recipe-labels.md)).
* **Auto-sprint** — a per-project cadence (weekly, every two weeks, monthly, or every N days) that completes the active sprint after its last inclusive day and opens the next window. An optional count keeps that many upcoming sprints planned ([Auto-sprint lookahead](../adr/auto-sprint-lookahead.md)).
* **Start date/time** — optional instant when work on an issue is meant to begin; when due is also set, start must not be after due ([ADR 029](../adr/ADR-029.md)).
* **Status** — a state in the shared, fixed workflow: *To Do*, *In Progress*, *In Review*, *Blocked*, *Done*, or *Cancelled*. *Done* and *Cancelled* are closed; only *Done* is completed ([ADR 020](../adr/cancelled-status.md)).
* **Story** — a deliverable unit of work; may belong to an Epic and may contain Subtasks.
* **Subtask** — a small unit of work beneath a Story.
* **Time remaining** — the effort a user expects an issue still needs; updated as work progresses.
* **Workflow** — the ordered set of shared statuses an issue moves through; fixed and shared across projects in v1.

## Related documents

* [Context](context.md)
* [Use cases](use-cases.md)
* [Domain model](domain-model.md)
* [Capabilities](capabilities.md)
* [v1 scope](v1-scope.md)
* [Data dictionary](data-dictionary.md)
* [Data model](../design/data-model.md)
