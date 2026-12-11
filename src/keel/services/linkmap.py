"""A chart of parent links and dependencies for the issues on one page."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from keel.db.models import Dependency, Issue, Project
from keel.domain.enums import DependencyKind
from keel.services import issues as issue_service
from keel.services.issues import IssueFilters

NODE_WIDTH = 168
NODE_HEIGHT = 72
GAP_X = 32
GAP_Y = 48
_PAD = 24
_TITLE = 28
_SLOT = NODE_WIDTH + GAP_X


@dataclass(frozen=True)
class LinkItem:
    """One issue that can appear on the chart."""

    issue_id: int
    parent_id: int | None
    project_key: str
    number: int
    key: str
    title: str
    type: str


@dataclass(frozen=True)
class LinkNode:
    """A box on the chart."""

    issue_id: int
    key: str
    title: str
    short_title: str
    type: str
    href: str
    x: float
    y: float


@dataclass(frozen=True)
class LinkEdge:
    """A parent link or a dependency drawn between two boxes."""

    kind: str
    text: str
    path: str
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class LinkMap:
    """The boxes, the lines, and the words that name each line."""

    nodes: tuple[LinkNode, ...]
    edges: tuple[LinkEdge, ...]
    width: float
    height: float
    node_width: int
    node_height: int
    empty: bool
    empty_note: str
    lonely_note: str
    intro: str


def open_linkmap(
    session: Session,
    assignee_id: int | None = None,
    *,
    project_id: int | None = None,
    filters: IssueFilters | None = None,
) -> LinkMap:
    """One person's assigned work, or one project's work, as a relationship map."""
    grouped = project_id is None
    items = _load(session, assignee_id, project_id, filters)
    edges = _dependency_rows(session, items)
    return arrange(items, edges, grouped=grouped)


def arrange(
    items: Sequence[LinkItem],
    dependencies: Sequence[tuple[int, int, str]],
    *,
    grouped: bool,
) -> LinkMap:
    """Place a parent forest, then draw dependency lines whose ends are both here."""
    by_id = {item.issue_id: item for item in items}
    children: dict[int | None, list[LinkItem]] = {}
    for item in items:
        parent_id = item.parent_id
        if parent_id not in by_id or parent_id == item.issue_id:
            parent_id = None
        children.setdefault(parent_id, []).append(item)
    for siblings in children.values():
        siblings.sort(key=_rank)

    width: dict[int, int] = {}

    def measure(item: LinkItem, stack: set[int]) -> int:
        if item.issue_id in stack:
            return 1
        stack.add(item.issue_id)
        kids = children.get(item.issue_id, ())
        total = sum(measure(kid, stack) for kid in kids) or 1
        stack.remove(item.issue_id)
        width[item.issue_id] = total
        return total

    for root in children.get(None, ()):
        measure(root, set())

    columns: dict[int, tuple[float, int]] = {}
    seen: set[int] = set()

    def place(item: LinkItem, column: float, row: int) -> None:
        if item.issue_id in seen:
            return
        seen.add(item.issue_id)
        kids = [
            kid for kid in children.get(item.issue_id, ()) if kid.issue_id not in seen
        ]
        span = width.get(item.issue_id, 1)
        columns[item.issue_id] = (column + (span - 1) / 2 if kids else column, row)
        cursor = column
        for kid in kids:
            place(kid, cursor, row + 1)
            cursor += width.get(kid.issue_id, 1)

    cursor = 0.0
    for root in children.get(None, ()):
        place(root, cursor, 0)
        cursor += width.get(root.issue_id, 1)
    for item in sorted(items, key=_rank):
        if item.issue_id in columns:
            continue
        measure(item, set())
        place(item, cursor, 0)
        cursor += width.get(item.issue_id, 1)

    nodes = tuple(
        LinkNode(
            issue_id=item.issue_id,
            key=item.key,
            title=item.title,
            short_title=_short(item.title),
            type=item.type,
            href=f"/issues/{item.key}",
            x=_round(columns[item.issue_id][0] * _SLOT),
            y=_round(columns[item.issue_id][1] * (NODE_HEIGHT + GAP_Y)),
        )
        for item in sorted(items, key=_rank)
        if item.issue_id in columns
    )
    placed = {node.issue_id: node for node in nodes}
    edges = _edges(items, placed, dependencies)
    if nodes:
        width_px = _round(max(node.x for node in nodes) + NODE_WIDTH + _PAD)
        height_px = _round(max(node.y for node in nodes) + NODE_HEIGHT + _PAD)
    else:
        width_px = 0.0
        height_px = 0.0
    return LinkMap(
        nodes=nodes,
        edges=edges,
        width=width_px,
        height=height_px,
        node_width=NODE_WIDTH,
        node_height=NODE_HEIGHT,
        empty=not nodes,
        empty_note=_empty(grouped),
        lonely_note=(
            ""
            if not nodes or edges
            else "These issues do not join each other by a parent link or a dependency."
        ),
        intro=_INTRO,
    )


_INTRO = (
    "Each issue sits under its parent. A gray line is that parent link. "
    "An arrow runs from the issue that blocks to the one it blocks. "
    "A dashed line relates two issues. "
    "A link is drawn only when both issues are on this chart."
)


def _edges(
    items: Sequence[LinkItem],
    placed: dict[int, LinkNode],
    dependencies: Sequence[tuple[int, int, str]],
) -> tuple[LinkEdge, ...]:
    by_id = {item.issue_id: item for item in items}
    found: list[LinkEdge] = []
    for item in items:
        parent_id = item.parent_id
        if parent_id is None or parent_id not in placed or item.issue_id not in placed:
            continue
        parent = by_id[parent_id]
        found.append(
            _edge(
                "parent",
                f"{parent.key} contains {item.key}",
                placed[parent_id],
                placed[item.issue_id],
            ),
        )
    for source_id, target_id, kind in dependencies:
        if source_id not in placed or target_id not in placed:
            continue
        source = by_id[source_id]
        target = by_id[target_id]
        if kind == DependencyKind.BLOCKS.value:
            text = f"{source.key} blocks {target.key}"
            edge_kind = "blocks"
        else:
            text = f"{source.key} relates to {target.key}"
            edge_kind = "relates_to"
        found.append(_edge(edge_kind, text, placed[source_id], placed[target_id]))
    found.sort(key=lambda edge: (_kind_order(edge.kind), edge.text))
    return tuple(found)


def _edge(kind: str, text: str, source: LinkNode, target: LinkNode) -> LinkEdge:
    x1, y1, x2, y2 = _anchors(source, target)
    return LinkEdge(
        kind=kind,
        text=text,
        path=_path(x1, y1, x2, y2, straight=kind == "parent"),
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
    )


def _anchors(source: LinkNode, target: LinkNode) -> tuple[float, float, float, float]:
    sx = _round(source.x + NODE_WIDTH / 2)
    tx = _round(target.x + NODE_WIDTH / 2)
    source_bottom = _round(source.y + NODE_HEIGHT)
    target_bottom = _round(target.y + NODE_HEIGHT)
    if source_bottom <= target.y:
        return sx, source_bottom, tx, target.y
    if target_bottom <= source.y:
        return sx, source.y, tx, target_bottom
    if source.x <= target.x:
        return (
            _round(source.x + NODE_WIDTH),
            _round(source.y + NODE_HEIGHT / 2),
            target.x,
            _round(target.y + NODE_HEIGHT / 2),
        )
    return (
        source.x,
        _round(source.y + NODE_HEIGHT / 2),
        _round(target.x + NODE_WIDTH),
        _round(target.y + NODE_HEIGHT / 2),
    )


def _path(x1: float, y1: float, x2: float, y2: float, *, straight: bool) -> str:
    if straight:
        return f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"
    low = _round(max(y1, y2) + 28)
    return (
        f"M {x1:.1f} {y1:.1f} "
        f"C {x1:.1f} {low:.1f}, {x2:.1f} {low:.1f}, {x2:.1f} {y2:.1f}"
    )


def _load(
    session: Session,
    assignee_id: int | None,
    project_id: int | None,
    filters: IssueFilters | None,
) -> list[LinkItem]:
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
    return [
        LinkItem(
            issue_id=issue.id,
            parent_id=issue.parent_id,
            project_key=project.key,
            number=issue.number,
            key=issue_service.issue_key(issue, project),
            title=issue.title,
            type=issue.type.value,
        )
        for issue, project in rows
    ]


def _dependency_rows(
    session: Session,
    items: Sequence[LinkItem],
) -> tuple[tuple[int, int, str], ...]:
    ids = tuple(item.issue_id for item in items)
    if len(ids) < 2:
        return ()
    rows = session.scalars(
        select(Dependency).where(
            Dependency.source_id.in_(ids),
            Dependency.target_id.in_(ids),
        ),
    ).all()
    return tuple(
        (row.source_id, row.target_id, row.kind.value)
        for row in sorted(
            rows,
            key=lambda row: (row.kind.value, row.source_id, row.target_id, row.id),
        )
    )


def _rank(item: LinkItem) -> tuple[str, int, int]:
    return (item.project_key, item.number, item.issue_id)


def _kind_order(kind: str) -> int:
    if kind == "parent":
        return 0
    if kind == "blocks":
        return 1
    return 2


def _short(title: str) -> str:
    text = " ".join(title.split())
    if len(text) <= _TITLE:
        return text
    return text[: _TITLE - 1].rstrip() + "…"


def _empty(grouped: bool) -> str:
    if grouped:
        return "Nothing assigned to you is on this chart."
    return "Nothing in this project is on this chart."


def _round(value: float) -> float:
    return round(value, 1)
