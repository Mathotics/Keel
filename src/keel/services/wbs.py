"""A work breakdown: the issue parent tree, a series recipe, or a grouping."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from keel.db.models import (
    Issue,
    Label,
    Project,
    Series,
    SeriesItem,
    SeriesItemLabel,
    SeriesLabel,
    Sprint,
    User,
)
from keel.domain.enums import (
    IssuePriority,
    IssueStatus,
    IssueType,
    SeriesState,
    label,
)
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
BREAKDOWNS: tuple[tuple[str, str], ...] = (
    ("parent", "Parent"),
    ("series", "Series"),
    ("sprint", "Sprint"),
    ("label", "Label"),
    ("assignee", "Assignee"),
)
_KNOWN = frozenset(key for key, _name in FIELD_ORDER)
_BREAKDOWN = frozenset(key for key, _name in BREAKDOWNS)
_UNASSIGNED = "Unassigned"
_UNSCHEDULED = "Unscheduled"
_UNLABELED = "Unlabeled"
_UNKNOWN = "Unknown"
_PROJECT = "Project"
_GROUP_LABEL = {"sprint": "Sprint", "label": "Label", "assignee": "Assignee"}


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
class WbsMode:
    """One way to break the same work down."""

    key: str
    label: str
    href: str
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
    breakdown: str
    breakdowns: tuple[WbsMode, ...]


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
    assignee_id: int | None
    sprint_id: int | None
    label_names: tuple[str, ...]


def parse_layout(raw: str | None) -> str:
    """`chart` selects the box diagram. Anything else is the outline."""
    return "chart" if raw == "chart" else "outline"


def parse_breakdown(raw: str | None) -> str:
    """A known breakdown name. Anything else stays on the issue parent tree."""
    return raw if raw in _BREAKDOWN else "parent"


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
    breakdown: str = "parent",
) -> tuple[tuple[str, str], ...]:
    """Query pairs that stay when the filter bar is applied or reset."""
    pairs: list[tuple[str, str]] = []
    shown = parse_breakdown(breakdown)
    if shown != "parent":
        pairs.append(("by", shown))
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


def _arrange(
    items: Sequence[WbsItem],
    *,
    breakdown: str,
    grouped: bool,
    fields: frozenset[str],
) -> tuple[WbsNode, ...]:
    if breakdown == "parent":
        return break_down(items, grouped=grouped, fields=fields)
    return _grouped_issues(
        items,
        breakdown=breakdown,
        grouped=grouped,
        fields=fields,
    )


def _grouped_issues(
    items: Sequence[WbsItem],
    *,
    breakdown: str,
    grouped: bool,
    fields: frozenset[str],
) -> tuple[WbsNode, ...]:
    """One group per sprint, label, or assignee. Issues are the leaves."""
    if not items:
        return ()
    kind = _GROUP_LABEL[breakdown]
    if not grouped:
        return _group_nodes(items, breakdown, "", 0, fields, kind)
    by_project: dict[int, list[WbsItem]] = {}
    for item in items:
        by_project.setdefault(item.project_id, []).append(item)
    projects = sorted(
        by_project,
        key=lambda project_id: by_project[project_id][0].project_key,
    )
    nodes: list[WbsNode] = []
    for index, project_id in enumerate(projects, start=1):
        sample = by_project[project_id][0]
        code = str(index)
        members = by_project[project_id]
        nodes.append(
            WbsNode(
                code=code,
                key=sample.project_key,
                title=sample.project_name,
                href=None,
                kind="project",
                depth=0,
                facts=_project_facts(members, fields, sample.currency),
                children=_group_nodes(
                    members,
                    breakdown,
                    code,
                    1,
                    fields,
                    kind,
                ),
            ),
        )
    return tuple(nodes)


def _group_nodes(
    items: Sequence[WbsItem],
    breakdown: str,
    prefix: str,
    depth: int,
    fields: frozenset[str],
    kind: str,
) -> tuple[WbsNode, ...]:
    buckets: dict[tuple[int, str, int | str], list[WbsItem]] = {}
    names: dict[tuple[int, str, int | str], str] = {}
    for item in items:
        for sort_key, name in _memberships(item, breakdown):
            buckets.setdefault(sort_key, []).append(item)
            names[sort_key] = name
    nodes: list[WbsNode] = []
    for index, sort_key in enumerate(sorted(buckets), start=1):
        members = sorted(
            buckets[sort_key],
            key=lambda item: (item.number, item.issue_id),
        )
        code = str(index) if not prefix else f"{prefix}.{index}"
        leaves = tuple(
            _leaf(item, f"{code}.{place}", depth + 1, fields)
            for place, item in enumerate(members, start=1)
        )
        nodes.append(
            WbsNode(
                code=code,
                key=names[sort_key],
                title="",
                href=None,
                kind="group",
                depth=depth,
                facts=_project_facts(
                    members,
                    fields,
                    members[0].currency,
                    type_name=kind,
                ),
                children=leaves,
            ),
        )
    return tuple(nodes)


def _memberships(
    item: WbsItem,
    breakdown: str,
) -> tuple[tuple[tuple[int, str, int | str], str], ...]:
    if breakdown == "sprint":
        if item.sprint_id is None:
            return (((1, "", ""), _UNSCHEDULED),)
        return (((0, item.sprint.casefold(), item.sprint_id), item.sprint),)
    if breakdown == "assignee":
        if item.assignee_id is None:
            return (((1, "", ""), _UNASSIGNED),)
        return (((0, item.assignee.casefold(), item.assignee_id), item.assignee),)
    if not item.label_names:
        return (((1, "", ""), _UNLABELED),)
    return tuple(((0, name.casefold(), name), name) for name in item.label_names)


def _leaf(
    item: WbsItem,
    code: str,
    depth: int,
    fields: frozenset[str],
) -> WbsNode:
    return WbsNode(
        code=code,
        key=item.key,
        title=item.title,
        href=f"/issues/{item.key}",
        kind=item.type.value,
        depth=depth,
        facts=_issue_facts(item, _rollup(item, ()), fields),
        children=(),
    )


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
    breakdown: str | None = None,
) -> WbsChart:
    """One person's assigned work, or one project's work, as a tree."""
    shown_layout = parse_layout(layout)
    shown_breakdown = parse_breakdown(breakdown)
    chosen = chosen_fields(show, explicit=explicit)
    grouped = project_id is None
    if shown_breakdown == "series":
        nodes = _series_nodes(
            session,
            assignee_id,
            project_id,
            filters,
            grouped=grouped,
            fields=chosen,
        )
    else:
        items = _load(session, assignee_id, project_id, filters)
        nodes = _arrange(
            items,
            breakdown=shown_breakdown,
            grouped=grouped,
            fields=chosen,
        )
    return WbsChart(
        layout=shown_layout,
        base=base,
        outline_href=_href(
            base,
            kept_pairs(
                "outline",
                chosen,
                explicit=explicit,
                breakdown=shown_breakdown,
            ),
        ),
        chart_href=_href(
            base,
            kept_pairs(
                "chart",
                chosen,
                explicit=explicit,
                breakdown=shown_breakdown,
            ),
        ),
        intro=_intro(grouped, shown_breakdown),
        empty=not nodes,
        empty_note=_empty_note(grouped, shown_breakdown),
        nodes=nodes,
        choices=tuple(
            WbsChoice(key=key, label=name, on=key in chosen)
            for key, name in FIELD_ORDER
        ),
        grouped=grouped,
        breakdown=shown_breakdown,
        breakdowns=tuple(
            WbsMode(
                key=key,
                label=name,
                href=_href(
                    base,
                    kept_pairs(
                        shown_layout,
                        chosen,
                        explicit=explicit,
                        breakdown=key,
                    ),
                ),
                on=key == shown_breakdown,
            )
            for key, name in BREAKDOWNS
        ),
    )


def _href(base: str, pairs: Sequence[tuple[str, str]]) -> str:
    if not pairs:
        return base
    return f"{base}?{urlencode(pairs)}"


def _intro(grouped: bool, breakdown: str) -> str:
    if breakdown == "series":
        if grouped:
            return (
                "Each project sits above its schedules. "
                "A recipe stays whole, and each item sits under its parent item."
            )
        return "Each schedule is a recipe. An item sits under its parent item."
    if breakdown == "sprint":
        lead = "Each project sits above its sprints. " if grouped else ""
        return (
            f"{lead}Issues are grouped by sprint. "
            "Unscheduled issues sit in their own group."
        )
    if breakdown == "label":
        lead = "Each project sits above its labels. " if grouped else ""
        return (
            f"{lead}Issues are grouped by label. "
            "An issue with several labels appears under each one. "
            "Unlabeled issues sit in their own group."
        )
    if breakdown == "assignee":
        lead = "Each project sits above its assignees. " if grouped else ""
        return (
            f"{lead}Issues are grouped by assignee. "
            "Unassigned issues sit in their own group."
        )
    if grouped:
        return (
            "Each project sits above its issue tree. "
            "A child whose parent is not listed starts a branch of its own."
        )
    return (
        "A child sits under its parent. "
        "A child whose parent is not listed starts a branch of its own."
    )


def _empty_note(grouped: bool, breakdown: str) -> str:
    if breakdown == "series":
        if grouped:
            return "No schedule assigned to you matches this breakdown."
        return "No schedule in this project matches this breakdown."
    if grouped:
        return "Nothing assigned to you matches this breakdown."
    return "Nothing in this project matches this breakdown."


def _series_nodes(
    session: Session,
    assignee_id: int | None,
    project_id: int | None,
    filters: IssueFilters | None,
    *,
    grouped: bool,
    fields: frozenset[str],
) -> tuple[WbsNode, ...]:
    """Schedule recipes. A parent item that is missing starts its own branch."""
    recipes = _load_series(session, assignee_id, project_id, filters)
    if not recipes:
        return ()
    if not grouped:
        return tuple(
            _recipe_node(recipe, str(index), 0, fields)
            for index, recipe in enumerate(recipes, start=1)
        )
    by_project: dict[int, list[_Recipe]] = {}
    for recipe in recipes:
        by_project.setdefault(recipe.project_id, []).append(recipe)
    projects = sorted(
        by_project,
        key=lambda project_id: by_project[project_id][0].project_key,
    )
    nodes: list[WbsNode] = []
    for index, project_id in enumerate(projects, start=1):
        sample = by_project[project_id][0]
        code = str(index)
        children = tuple(
            _recipe_node(recipe, f"{code}.{place}", 1, fields)
            for place, recipe in enumerate(by_project[project_id], start=1)
        )
        nodes.append(
            WbsNode(
                code=code,
                key=sample.project_key,
                title=sample.project_name,
                href=None,
                kind="project",
                depth=0,
                facts=_shell_facts(fields, _PROJECT),
                children=children,
            ),
        )
    return tuple(nodes)


@dataclass(frozen=True)
class _RecipeItem:
    item_id: int
    parent_item_id: int | None
    position: int
    title: str
    type: IssueType
    priority: IssuePriority
    assignee_id: int | None
    assignee: str
    labels: tuple[str, ...]


@dataclass(frozen=True)
class _Recipe:
    series_id: int
    project_id: int
    project_key: str
    project_name: str
    title: str
    type: IssueType
    priority: IssuePriority
    state: SeriesState
    assignee_id: int | None
    assignee: str
    labels: tuple[str, ...]
    starts: date
    ends: date | None
    href: str
    items: tuple[_RecipeItem, ...]


def _load_series(
    session: Session,
    assignee_id: int | None,
    project_id: int | None,
    filters: IssueFilters | None,
) -> list[_Recipe]:
    statement = (
        select(Series, Project)
        .join(Project, Series.project_id == Project.id)
        .where(Series.state != SeriesState.STOPPED)
    )
    if project_id is not None:
        statement = statement.where(Series.project_id == project_id)
    elif filters is not None and (filters.projects_limited or filters.project_ids):
        if not filters.project_ids:
            return []
        statement = statement.where(Series.project_id.in_(tuple(filters.project_ids)))
    rows = list(session.execute(statement).all())
    if not rows:
        return []
    series_ids = [series.id for series, _project in rows]
    item_rows = list(
        session.scalars(
            select(SeriesItem)
            .where(
                SeriesItem.series_id.in_(series_ids),
                SeriesItem.removed.is_(False),
            )
            .order_by(SeriesItem.position, SeriesItem.id),
        ).all(),
    )
    by_series: dict[int, list[SeriesItem]] = {}
    for item in item_rows:
        by_series.setdefault(item.series_id, []).append(item)
    series_labels = _label_names(
        session,
        SeriesLabel.series_id,
        SeriesLabel.label_id,
        series_ids,
    )
    item_labels = _label_names(
        session,
        SeriesItemLabel.series_item_id,
        SeriesItemLabel.label_id,
        [item.id for item in item_rows],
    )
    people = _people(
        session,
        [
            person
            for series, _project in rows
            if (person := series.assignee_id) is not None
        ]
        + [item.assignee_id for item in item_rows if item.assignee_id is not None],
    )
    recipes: list[_Recipe] = []
    for series, project in rows:
        items = tuple(
            _RecipeItem(
                item_id=item.id,
                parent_item_id=item.parent_item_id,
                position=item.position,
                title=item.title,
                type=item.type,
                priority=item.priority,
                assignee_id=item.assignee_id,
                assignee=_person_name(item.assignee_id, people),
                labels=tuple(item_labels.get(item.id, ())),
            )
            for item in by_series.get(series.id, ())
        )
        if assignee_id is not None and not _assigned_to(
            series.assignee_id,
            items,
            assignee_id,
        ):
            continue
        labels = tuple(series_labels.get(series.id, ()))
        if filters is not None and not _recipe_matches(series, labels, items, filters):
            continue
        recipes.append(
            _Recipe(
                series_id=series.id,
                project_id=project.id,
                project_key=project.key,
                project_name=project.name,
                title=series.title,
                type=series.type,
                priority=series.priority,
                state=series.state,
                assignee_id=series.assignee_id,
                assignee=_person_name(series.assignee_id, people),
                labels=labels,
                starts=series.starts_on,
                ends=series.ends_on,
                href=f"/projects/{project.key}/schedules/{series.id}",
                items=items,
            ),
        )
    recipes.sort(
        key=lambda recipe: (recipe.project_key, recipe.title, recipe.series_id),
    )
    return recipes


def _assigned_to(
    owner_id: int | None,
    items: Sequence[_RecipeItem],
    assignee_id: int,
) -> bool:
    if owner_id == assignee_id:
        return True
    return any(item.assignee_id == assignee_id for item in items)


def _recipe_matches(
    series: Series,
    labels: Sequence[str],
    items: Sequence[_RecipeItem],
    filters: IssueFilters,
) -> bool:
    """Type, priority, assignee, and label apply. Status, sprint, and dates do not."""
    if filters.require_type and not filters.types:
        return False
    nodes = [
        (series.type, series.priority, series.assignee_id, tuple(labels)),
        *((item.type, item.priority, item.assignee_id, item.labels) for item in items),
    ]
    return any(_node_matches(node, filters) for node in nodes)


def _node_matches(
    node: tuple[IssueType, IssuePriority, int | None, tuple[str, ...]],
    filters: IssueFilters,
) -> bool:
    kind, priority, assignee_id, names = node
    if filters.types and set(filters.types) != set(IssueType):
        if kind not in filters.types:
            return False
    elif filters.type is not None and kind is not filters.type:
        return False
    if filters.priorities:
        if priority not in filters.priorities:
            return False
    elif filters.priority is not None and priority is not filters.priority:
        return False
    if filters.assignee_any:
        chosen = assignee_id is None and filters.unassigned
        chosen = chosen or (
            assignee_id is not None and assignee_id in filters.assignee_ids
        )
        if not chosen:
            return False
    elif filters.unassigned:
        if assignee_id is not None:
            return False
    elif filters.assignee_id is not None and assignee_id != filters.assignee_id:
        return False
    if filters.label_any:
        named = any(name in filters.labels for name in names)
        if not named and not (filters.unlabeled and not names):
            return False
    elif filters.unlabeled:
        if names:
            return False
    elif filters.label is not None and filters.label not in names:
        return False
    return True


def _recipe_node(
    recipe: _Recipe,
    code: str,
    depth: int,
    fields: frozenset[str],
) -> WbsNode:
    present = {item.item_id for item in recipe.items}
    children: dict[int | None, list[_RecipeItem]] = {}
    for item in recipe.items:
        parent = item.parent_item_id if item.parent_item_id in present else None
        children.setdefault(parent, []).append(item)
    for group in children.values():
        group.sort(key=lambda item: (item.position, item.item_id))
    return WbsNode(
        code=code,
        key=recipe.title,
        title="",
        href=recipe.href,
        kind=recipe.type.value,
        depth=depth,
        facts=_recipe_facts(
            type_value=label(recipe.type),
            status_value=label(recipe.state),
            priority=label(recipe.priority),
            assignee=recipe.assignee,
            labels=recipe.labels,
            start=recipe.starts,
            due=recipe.ends,
            fields=fields,
        ),
        children=_item_nodes(children, None, code, depth + 1, fields, recipe.href),
    )


def _item_nodes(
    children: dict[int | None, list[_RecipeItem]],
    parent: int | None,
    prefix: str,
    depth: int,
    fields: frozenset[str],
    href: str,
) -> tuple[WbsNode, ...]:
    nodes: list[WbsNode] = []
    for index, item in enumerate(children.get(parent, ()), start=1):
        code = f"{prefix}.{index}"
        nodes.append(
            WbsNode(
                code=code,
                key=item.title,
                title="",
                href=href,
                kind=item.type.value,
                depth=depth,
                facts=_recipe_facts(
                    type_value=label(item.type),
                    status_value=NONE,
                    priority=label(item.priority),
                    assignee=item.assignee,
                    labels=item.labels,
                    start=None,
                    due=None,
                    fields=fields,
                ),
                children=_item_nodes(
                    children,
                    item.item_id,
                    code,
                    depth + 1,
                    fields,
                    href,
                ),
            ),
        )
    return tuple(nodes)


def _recipe_facts(
    *,
    type_value: str,
    status_value: str,
    priority: str,
    assignee: str,
    labels: Sequence[str],
    start: date | None,
    due: date | None,
    fields: frozenset[str],
) -> tuple[WbsFact, ...]:
    facts: list[WbsFact] = []
    if "type" in fields:
        facts.append(WbsFact("Type", type_value))
    if "status" in fields:
        facts.append(WbsFact("Status", status_value))
    if "priority" in fields:
        facts.append(WbsFact("Priority", priority))
    if "assignee" in fields:
        facts.append(WbsFact("Assignee", assignee))
    if "sprint" in fields:
        facts.append(WbsFact("Sprint", NONE))
    if "labels" in fields:
        facts.append(WbsFact("Labels", ", ".join(labels) if labels else NONE))
    if "points" in fields:
        facts.append(WbsFact("Story points", NONE))
    if "effort" in fields:
        facts.append(WbsFact("Estimate", NONE))
        facts.append(WbsFact("Remaining", NONE))
        facts.append(WbsFact("Spent", NONE))
    if "cost" in fields:
        facts.append(WbsFact("Planned", NONE))
        facts.append(WbsFact("Earned", NONE))
        facts.append(WbsFact("Actual", NONE))
    if "dates" in fields:
        facts.append(WbsFact("Start", _date_label(start)))
        facts.append(WbsFact("Due", _date_label(due)))
    if "progress" in fields:
        facts.append(WbsFact("Progress", NONE))
    return tuple(facts)


def _shell_facts(fields: frozenset[str], type_name: str) -> tuple[WbsFact, ...]:
    facts: list[WbsFact] = []
    if "type" in fields:
        facts.append(WbsFact("Type", type_name))
    if "effort" in fields:
        facts.append(WbsFact("Estimate", NONE))
        facts.append(WbsFact("Remaining", NONE))
        facts.append(WbsFact("Spent", NONE))
    if "cost" in fields:
        facts.append(WbsFact("Planned", NONE))
        facts.append(WbsFact("Earned", NONE))
        facts.append(WbsFact("Actual", NONE))
    if "progress" in fields:
        facts.append(WbsFact("Progress", NONE))
    return tuple(facts)


def _label_names(
    session: Session,
    owner: Any,
    label_id: Any,
    owner_ids: Sequence[int],
) -> dict[int, list[str]]:
    found: dict[int, list[str]] = {owner_id: [] for owner_id in owner_ids}
    if not owner_ids:
        return found
    rows = session.execute(
        select(owner, Label.name)
        .join(Label, Label.id == label_id)
        .where(owner.in_(tuple(owner_ids)))
        .order_by(Label.name),
    ).all()
    for owner_id, name in rows:
        found[int(owner_id)].append(name)
    return found


def _people(session: Session, person_ids: Sequence[int]) -> dict[int, str]:
    unique = set(person_ids)
    if not unique:
        return {}
    return {
        user.id: user.display_name
        for user in session.scalars(select(User).where(User.id.in_(unique))).all()
    }


def _person_name(person_id: int | None, people: dict[int, str]) -> str:
    if person_id is None:
        return _UNASSIGNED
    return people.get(person_id, _UNKNOWN)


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
        assignee_id=issue.assignee_id,
        sprint_id=issue.sprint_id,
        label_names=tuple(names),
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
    *,
    type_name: str = _PROJECT,
) -> tuple[WbsFact, ...]:
    rollup = _rollup_of(items)
    facts: list[WbsFact] = []
    if "type" in fields:
        facts.append(WbsFact("Type", type_name))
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
