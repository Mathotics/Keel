"""A work breakdown of the issue parent tree."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from keel.db.models import Issue, Project, Sprint, User
from keel.domain.enums import IssuePriority, IssueStatus, IssueType, label
from keel.domain.money import format_money_display
from keel.domain.rollup import EffortNode, Rollup, compute_rollup
from keel.services import issues as issue_service
from keel.services import labels as label_service
from keel.services.history import NONE, effort_label
from keel.services.home import _calendar_day
from keel.services.issues import IssueFilters

FIELD_ORDER: tuple[tuple[str, str], ...] = (
    ("type", "Type"),
    ("status", "Status"),
    ("priority", "Priority"),
    ("assignee", "Assignee"),
    ("sprint", "Sprint"),
    ("labels", "Labels"),
    ("points", "Story points"),
    ("effort", "Effort"),
    ("cost", "Cost"),
    ("dates", "Dates"),
    ("progress", "Progress"),
)
DEFAULT_FIELDS = frozenset({"type", "status"})
_KNOWN = frozenset(key for key, _name in FIELD_ORDER)
_UNASSIGNED = "Unassigned"
_UNSCHEDULED = "Unscheduled"
_UNKNOWN = "Unknown"
_PROJECT = "Project"


@dataclass(frozen=True)
class WbsFact:
    """One chosen value on a node."""

    label: str
    value: str


@dataclass(frozen=True)
class WbsChoice:
    """A field the reader can turn on or off."""

    key: str
    label: str
    on: bool


@dataclass(frozen=True)
class WbsNode:
    """One box in the breakdown."""

    code: str
    key: str
    title: str
    href: str | None
    kind: str
    depth: int
    facts: tuple[WbsFact, ...]
    children: tuple["WbsNode", ...]


@dataclass(frozen=True)
class WbsChart:
    """The outline or the box chart for one page."""

    layout: str
    base: str
    outline_href: str
    chart_href: str
    intro: str
    empty: bool
    empty_note: str
    nodes: tuple[WbsNode, ...]
    choices: tuple[WbsChoice, ...]
    grouped: bool


@dataclass(frozen=True)
class WbsItem:
    """One issue ready to place. Tests build these without the database."""

    issue_id: int
    parent_id: int | None
    project_id: int
    project_key: str
    project_name: str
    currency: str
    number: int
    key: str
    title: str
    type: IssueType
    status: IssueStatus
    priority: IssuePriority
    assignee: str
    sprint: str
    labels: str
    points: int | None
    estimate: int | None
    remaining: int | None
    spent: int | None
    planned: int | None
    earned: int | None
    actual: int | None
    start: date | None
    due: date | None


def parse_layout(raw: str | None) -> str:
    """`chart` selects the box diagram. Anything else is the outline."""
    return "chart" if raw == "chart" else "outline"


def chosen_fields(show: Sequence[str], *, explicit: bool) -> frozenset[str]:
    """Missing field form means type and status. A submitted form keeps the checks."""
    if not explicit:
        return frozenset(DEFAULT_FIELDS)
    return frozenset(item for item in show if item in _KNOWN)


def kept_pairs(
    layout: str,
    chosen: frozenset[str],
    *,
    explicit: bool,
) -> tuple[tuple[str, str], ...]:
    """Query pairs that stay when the filter bar is applied or reset."""
    pairs: list[tuple[str, str]] = []
    if parse_layout(layout) == "chart":
        pairs.append(("layout", "chart"))
    if explicit:
        pairs.append(("fields", "1"))
        for key, _name in FIELD_ORDER:
            if key in chosen:
                pairs.append(("show", key))
    return tuple(pairs)


def break_down(
    items: Sequence[WbsItem],
    *,
    grouped: bool,
    fields: frozenset[str],
) -> tuple[WbsNode, ...]:
    """Parent before children. A parent that is not in the set is skipped."""
    if not items:
        return ()
    present = {item.issue_id for item in items}
    children: dict[int | None, list[WbsItem]] = {}
    for item in items:
        parent = item.parent_id if item.parent_id in present else None
        children.setdefault(parent, []).append(item)
    for group in children.values():
        group.sort(key=lambda item: (item.number, item.issue_id))
    if not grouped:
        return tuple(_issue_nodes(children, None, "", 0, fields, set()))
    by_project: dict[int, list[WbsItem]] = {}
    for item in children.get(None, ()):
        by_project.setdefault(item.project_id, []).append(item)
    projects = sorted(
        by_project,
        key=lambda project_id: by_project[project_id][0].project_key,
    )
    nodes: list[WbsNode] = []
    for index, project_id in enumerate(projects, start=1):
        sample = by_project[project_id][0]
        code = str(index)
        issue_nodes = _issue_nodes(
            children,
            None,
            code,
            1,
            fields,
            set(),
            project_id=project_id,
        )
        covered = [
            item
            for root in by_project[project_id]
            for item in (root, *_descendants(root.issue_id, children))
        ]
        nodes.append(
            WbsNode(
                code=code,
                key=sample.project_key,
                title=sample.project_name,
                href=None,
                kind="project",
                depth=0,
                facts=_project_facts(covered, fields, sample.currency),
                children=issue_nodes,
            ),
        )
    return tuple(nodes)


def open_wbs(
    session: Session,
    assignee_id: int | None = None,
    *,
    project_id: int | None = None,
    base: str = "/wbs",
    filters: IssueFilters | None = None,
    layout: str | None = None,
    show: Sequence[str] = (),
    explicit: bool = False,
) -> WbsChart:
    """One person's assigned issues, or one project's issues, as a tree."""
    shown_layout = parse_layout(layout)
    chosen = chosen_fields(show, explicit=explicit)
    grouped = project_id is None
    items = _load(session, assignee_id, project_id, filters)
    nodes = break_down(items, grouped=grouped, fields=chosen)
    pairs = dict(explicit=explicit)
    return WbsChart(
        layout=shown_layout,
        base=base,
        outline_href=_href(base, kept_pairs("outline", chosen, **pairs)),
        chart_href=_href(base, kept_pairs("chart", chosen, **pairs)),
        intro=_intro(grouped),
        empty=not nodes,
        empty_note=_empty_note(grouped),
        nodes=nodes,
        choices=tuple(
            WbsChoice(key=key, label=name, on=key in chosen)
            for key, name in FIELD_ORDER
        ),
        grouped=grouped,
    )


def _href(base: str, pairs: Sequence[tuple[str, str]]) -> str:
    if not pairs:
        return base
    return f"{base}?{urlencode(pairs)}"


def _intro(grouped: bool) -> str:
    if grouped:
        return (
            "Each project sits above its issue tree. "
            "A child whose parent is not listed starts a branch of its own."
        )
    return (
        "A child sits under its parent. "
        "A child whose parent is not listed starts a branch of its own."
    )


def _empty_note(grouped: bool) -> str:
    if grouped:
        return "Nothing assigned to you matches this breakdown."
    return "Nothing in this project matches this breakdown."


def _load(
    session: Session,
    assignee_id: int | None,
    project_id: int | None,
    filters: IssueFilters | None,
) -> list[WbsItem]:
    statement = select(Issue, Project).join(Project, Issue.project_id == Project.id)
    if project_id is not None:
        statement = statement.where(Issue.project_id == project_id)
    elif assignee_id is not None:
        statement = statement.where(Issue.assignee_id == assignee_id)
    else:
        return []
    if filters is not None:
        statement = issue_service.restrict(statement, filters)
    rows = list(session.execute(statement).all())
    if not rows:
        return []
    issue_ids = [issue.id for issue, _project in rows]
    label_names = label_service.names_for_issues(session, issue_ids)
    assignee_ids = {
        issue.assignee_id for issue, _project in rows if issue.assignee_id is not None
    }
    sprint_ids = {
        issue.sprint_id for issue, _project in rows if issue.sprint_id is not None
    }
    people = (
        {
            user.id: user.display_name
            for user in session.scalars(
                select(User).where(User.id.in_(assignee_ids))
            ).all()
        }
        if assignee_ids
        else {}
    )
    sprints = (
        {
            sprint.id: sprint.name
            for sprint in session.scalars(
                select(Sprint).where(Sprint.id.in_(sprint_ids))
            ).all()
        }
        if sprint_ids
        else {}
    )
    return [
        _item(issue, project, label_names.get(issue.id, []), people, sprints)
        for issue, project in rows
    ]


def _item(
    issue: Issue,
    project: Project,
    names: Sequence[str],
    people: dict[int, str],
    sprints: dict[int, str],
) -> WbsItem:
    if issue.assignee_id is None:
        assignee = _UNASSIGNED
    else:
        assignee = people.get(issue.assignee_id, _UNKNOWN)
    if issue.sprint_id is None:
        sprint = _UNSCHEDULED
    else:
        sprint = sprints.get(issue.sprint_id, _UNKNOWN)
    return WbsItem(
        issue_id=issue.id,
        parent_id=issue.parent_id,
        project_id=project.id,
        project_key=project.key,
        project_name=project.name,
        currency=project.currency,
        number=issue.number,
        key=issue_service.issue_key(issue, project),
        title=issue.title,
        type=issue.type,
        status=issue.status,
        priority=issue.priority,
        assignee=assignee,
        sprint=sprint,
        labels=", ".join(names) if names else NONE,
        points=issue.story_points,
        estimate=issue.estimate_minutes,
        remaining=issue.remaining_minutes,
        spent=issue.spent_minutes,
        planned=issue.planned_value_cents,
        earned=issue.earned_value_cents,
        actual=issue.actual_cost_cents,
        start=_day(issue.start_at),
        due=_day(issue.due_at),
    )


def _day(value: datetime | None) -> date | None:
    if value is None:
        return None
    return _calendar_day(value)


def _issue_nodes(
    children: dict[int | None, list[WbsItem]],
    parent: int | None,
    prefix: str,
    depth: int,
    fields: frozenset[str],
    seen: set[int],
    *,
    project_id: int | None = None,
) -> tuple[WbsNode, ...]:
    group = [
        item
        for item in children.get(parent, ())
        if project_id is None or item.project_id == project_id
    ]
    nodes: list[WbsNode] = []
    index = 0
    for item in group:
        if item.issue_id in seen:
            continue
        seen.add(item.issue_id)
        index += 1
        code = str(index) if not prefix else f"{prefix}.{index}"
        nested = _issue_nodes(
            children,
            item.issue_id,
            code,
            depth + 1,
            fields,
            seen,
        )
        rollup = _rollup(item, _descendants(item.issue_id, children))
        nodes.append(
            WbsNode(
                code=code,
                key=item.key,
                title=item.title,
                href=f"/issues/{item.key}",
                kind=item.type.value,
                depth=depth,
                facts=_issue_facts(item, rollup, fields),
                children=nested,
            ),
        )
    return tuple(nodes)


def _descendants(
    parent_id: int,
    children: dict[int | None, list[WbsItem]],
) -> tuple[WbsItem, ...]:
    found: list[WbsItem] = []
    waiting = list(children.get(parent_id, ()))
    visited: set[int] = set()
    while waiting:
        item = waiting.pop(0)
        if item.issue_id in visited:
            continue
        visited.add(item.issue_id)
        found.append(item)
        waiting.extend(children.get(item.issue_id, ()))
    return tuple(found)


def _project_facts(
    items: Sequence[WbsItem],
    fields: frozenset[str],
    currency: str,
) -> tuple[WbsFact, ...]:
    rollup = _rollup_of(items)
    facts: list[WbsFact] = []
    if "type" in fields:
        facts.append(WbsFact("Type", _PROJECT))
    if "effort" in fields:
        facts.extend(_effort_facts(rollup, own=False))
    if "cost" in fields:
        facts.extend(_cost_facts(rollup, currency, own=False))
    if "progress" in fields:
        facts.append(WbsFact("Progress", rollup.progress_sentence()))
    return tuple(facts)


def _issue_facts(
    item: WbsItem,
    rollup: Rollup,
    fields: frozenset[str],
) -> tuple[WbsFact, ...]:
    facts: list[WbsFact] = []
    if "type" in fields:
        facts.append(WbsFact("Type", label(item.type)))
    if "status" in fields:
        facts.append(WbsFact("Status", label(item.status)))
    if "priority" in fields:
        facts.append(WbsFact("Priority", label(item.priority)))
    if "assignee" in fields:
        facts.append(WbsFact("Assignee", item.assignee))
    if "sprint" in fields:
        facts.append(WbsFact("Sprint", item.sprint))
    if "labels" in fields:
        facts.append(WbsFact("Labels", item.labels))
    if "points" in fields:
        points = NONE if item.points is None else str(item.points)
        facts.append(WbsFact("Story points", points))
    if "effort" in fields:
        facts.extend(
            _effort_facts(
                rollup,
                own=True,
                estimate=item.estimate,
                remaining=item.remaining,
                spent=item.spent,
            ),
        )
    if "cost" in fields:
        facts.extend(
            _cost_facts(
                rollup,
                item.currency,
                own=True,
                planned=item.planned,
                earned=item.earned,
                actual=item.actual,
            ),
        )
    if "dates" in fields:
        facts.append(WbsFact("Start", _date_label(item.start)))
        facts.append(WbsFact("Due", _date_label(item.due)))
    if "progress" in fields:
        value = rollup.progress_sentence() if rollup.descendants else NONE
        facts.append(WbsFact("Progress", value))
    return tuple(facts)


def _effort_facts(
    rollup: Rollup,
    *,
    own: bool,
    estimate: int | None = None,
    remaining: int | None = None,
    spent: int | None = None,
) -> tuple[WbsFact, ...]:
    facts: list[WbsFact] = []
    if own:
        facts.append(WbsFact("Estimate", effort_label(estimate)))
        facts.append(WbsFact("Remaining", effort_label(remaining)))
        facts.append(WbsFact("Spent", effort_label(spent)))
    if rollup.descendants or not own:
        facts.append(
            WbsFact(
                "Estimate rollup" if own else "Estimate",
                effort_label(rollup.estimate_minutes),
            ),
        )
        facts.append(
            WbsFact(
                "Remaining rollup" if own else "Remaining",
                effort_label(rollup.remaining_minutes),
            ),
        )
        facts.append(
            WbsFact(
                "Spent rollup" if own else "Spent",
                effort_label(rollup.spent_minutes),
            ),
        )
    return tuple(facts)


def _cost_facts(
    rollup: Rollup,
    currency: str,
    *,
    own: bool,
    planned: int | None = None,
    earned: int | None = None,
    actual: int | None = None,
) -> tuple[WbsFact, ...]:
    facts: list[WbsFact] = []
    if own:
        facts.append(WbsFact("Planned", _money(planned, currency)))
        facts.append(WbsFact("Earned", _money(earned, currency)))
        facts.append(WbsFact("Actual", _money(actual, currency)))
    if rollup.descendants or not own:
        facts.append(
            WbsFact(
                "Planned rollup" if own else "Planned",
                _money(rollup.planned_value_cents, currency),
            ),
        )
        facts.append(
            WbsFact(
                "Earned rollup" if own else "Earned",
                _money(rollup.earned_value_cents, currency),
            ),
        )
        facts.append(
            WbsFact(
                "Actual rollup" if own else "Actual",
                _money(rollup.actual_cost_cents, currency),
            ),
        )
    return tuple(facts)


def _rollup(item: WbsItem, descendants: Sequence[WbsItem]) -> Rollup:
    return compute_rollup(
        item.issue_id,
        (_effort(item), *(_effort(child) for child in descendants)),
    )


def _rollup_of(items: Sequence[WbsItem]) -> Rollup:
    root = EffortNode(
        id=0,
        estimate_minutes=None,
        remaining_minutes=None,
        status=IssueStatus.TODO,
    )
    return compute_rollup(0, (root, *(_effort(item) for item in items)))


def _effort(item: WbsItem) -> EffortNode:
    return EffortNode(
        id=item.issue_id,
        estimate_minutes=item.estimate,
        remaining_minutes=item.remaining,
        spent_minutes=item.spent,
        status=item.status,
        planned_value_cents=item.planned,
        earned_value_cents=item.earned,
        actual_cost_cents=item.actual,
    )


def _money(cents: int | None, currency: str) -> str:
    if cents is None:
        return NONE
    return format_money_display(cents, currency)


def _date_label(value: date | None) -> str:
    if value is None:
        return NONE
    return value.isoformat()
