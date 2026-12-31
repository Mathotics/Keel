"""Home widget cards: saved configuration plus the current rows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urlencode

from fastapi import Request
from sqlalchemy.orm import Session

from keel.domain.chart import chart_error, chart_from_rows
from keel.domain.enums import (
    IssuePriority,
    IssueStatus,
    IssueType,
    statuses_in_workflow_order,
)
from keel.domain.errors import DomainError, PermissionDeniedError, WidgetKeyError
from keel.domain.widget import (
    INBOX_WIDGET_EXTRAS,
    is_chart_widget,
    is_inbox_widget,
    is_sql_widget,
)
from keel.services import query as query_service
from keel.services import widgets as widget_service
from keel.services.access import Access
from keel.services.home import HomeInbox, HomeRow
from keel.services.query import QueryResult
from keel.services.widgets import WidgetView
from keel.settings import KeelSettings
from keel.web.chart import chart_svg
from keel.web.home_layout import section_rows
from keel.web.inbox import fold_key
from keel.web.paging import (
    DEFAULT_PAGE_SIZE,
    PagerRequest,
    TablePager,
    page_rows,
    table_pagers,
)

_STATUS_ORDER = {
    status: index for index, status in enumerate(statuses_in_workflow_order())
}
_TYPE_ORDER = {item: index for index, item in enumerate(IssueType)}
_PRIORITY_ORDER = {item: index for index, item in enumerate(IssuePriority)}
_STATUS_VALUES = {item: index for index, item in enumerate(IssueStatus)}
_SORT_COLUMNS = frozenset(
    {
        "key",
        "type",
        "priority",
        "title",
        "project",
        "start",
        "due",
        "sprint",
        "occurrence",
        "completed",
        "status",
    }
)


@dataclass(frozen=True)
class ColumnSort:
    href: str
    aria: str


@dataclass(frozen=True)
class WidgetCard:
    widget: WidgetView
    result: QueryResult | None
    error: str
    rows: tuple[tuple[object, ...], ...]
    inbox_rows: tuple[HomeRow, ...] = ()
    extra: str | None = None
    pager: TablePager | None = None
    collapsed: bool = False
    fold_key: str = ""
    count: int = 0
    sorts: dict[str, ColumnSort] | None = None
    chart_svg: str = ""

    @property
    def inbox(self) -> bool:
        return is_inbox_widget(self.widget.widget_type)

    @property
    def chart(self) -> bool:
        return is_chart_widget(self.widget.widget_type)


def home_cards(
    session: Session,
    access: Access,
    settings: KeelSettings,
    request: Request,
    inbox: HomeInbox,
    collapsed: frozenset[str],
) -> list[WidgetCard]:
    if access.user_id is None:
        return []
    widgets = widget_service.list_widgets(session, access.user_id, settings)
    inbox_widgets = [
        widget for widget in widgets if is_inbox_widget(widget.widget_type)
    ]
    sorted_rows = {
        widget.widget_type: _sorted_inbox_rows(
            section_rows(inbox, widget.widget_type),
            request,
            widget.widget_type,
        )
        for widget in inbox_widgets
    }
    pagers = table_pagers(
        "/",
        [
            PagerRequest(
                label="Issues per page",
                field_id=f"home-{widget.widget_type}-size",
                aria_label=f"{widget.title} pages",
                empty="0 issues",
                total=len(sorted_rows[widget.widget_type]),
                page=_query_int(request, f"{widget.widget_type}_page", 1),
                size=_query_int(
                    request, f"{widget.widget_type}_size", DEFAULT_PAGE_SIZE
                ),
                key=widget.widget_type,
                keep=_sort_keep(request, widget.widget_type),
            )
            for widget in inbox_widgets
        ],
    )
    pager_by_type = {
        widget.widget_type: pager
        for widget, pager in zip(inbox_widgets, pagers, strict=True)
    }
    cards: list[WidgetCard] = []
    for widget in widgets:
        if is_sql_widget(widget.widget_type):
            cards.append(
                run_card(
                    session,
                    access,
                    settings,
                    widget,
                    collapsed=fold_key(widget.id) in collapsed,
                )
            )
            continue
        rows = sorted_rows[widget.widget_type]
        pager = pager_by_type[widget.widget_type]
        cards.append(
            WidgetCard(
                widget=widget,
                result=None,
                error="",
                rows=(),
                inbox_rows=tuple(page_rows(rows, pager.window)),
                extra=INBOX_WIDGET_EXTRAS[widget.widget_type],
                pager=pager,
                collapsed=widget.widget_type in collapsed,
                fold_key=widget.widget_type,
                count=len(rows),
                sorts=_column_sorts(request, widget.widget_type),
            ),
        )
    return cards


def run_card(
    session: Session,
    access: Access,
    settings: KeelSettings,
    widget: WidgetView,
    *,
    collapsed: bool = False,
) -> WidgetCard:
    key = fold_key(widget.id)
    if not access.allows("run_query"):
        return WidgetCard(
            widget=widget,
            result=None,
            error="Run SQL queries is required to refresh this widget.",
            rows=(),
            collapsed=collapsed,
            fold_key=key,
        )
    try:
        result = query_service.run_query(session, access, widget.sql, settings)
    except (DomainError, PermissionDeniedError, WidgetKeyError) as exc:
        message = getattr(exc, "message", str(exc))
        return WidgetCard(
            widget=widget,
            result=None,
            error=message,
            rows=(),
            collapsed=collapsed,
            fold_key=key,
        )
    rows = result.rows
    if widget.row_limit is not None:
        rows = rows[: widget.row_limit]
    svg = ""
    error = ""
    if is_chart_widget(widget.widget_type) and rows:
        try:
            svg = chart_svg(
                chart_from_rows(widget.widget_type, result.columns, rows),
                widget.title,
            )
        except ValueError as exc:
            error = chart_error(str(exc))
    return WidgetCard(
        widget=widget,
        result=result,
        error=error,
        rows=rows,
        collapsed=collapsed,
        fold_key=key,
        count=len(rows),
        chart_svg=svg,
    )


def preview_card(
    session: Session,
    access: Access,
    settings: KeelSettings,
    sql: str,
    row_limit: int | None,
) -> tuple[QueryResult | None, str, tuple[tuple[object, ...], ...]]:
    try:
        result = query_service.run_query(session, access, sql, settings)
    except DomainError as exc:
        return None, exc.message, ()
    rows = result.rows
    if row_limit is not None:
        rows = rows[:row_limit]
    return result, "", rows


def _sorted_inbox_rows(
    rows: tuple[HomeRow, ...],
    request: Request,
    key: str,
) -> tuple[HomeRow, ...]:
    column = request.query_params.get(f"{key}_sort", "")
    direction = request.query_params.get(f"{key}_dir", "asc")
    if column not in _SORT_COLUMNS:
        return rows
    reverse = direction == "desc"
    return tuple(
        sorted(rows, key=lambda row: _sort_value(row, column), reverse=reverse)
    )


def _sort_value(row: HomeRow, column: str) -> tuple[object, ...]:
    if column == "key":
        return (row.project.key, row.issue.number)
    if column == "type":
        return (_TYPE_ORDER.get(row.issue.type, 99),)
    if column == "priority":
        return (_PRIORITY_ORDER.get(row.issue.priority, 99),)
    if column == "title":
        return (row.issue.title.casefold(),)
    if column == "project":
        return (row.project.key,)
    if column == "start":
        return _when_key(row.issue.start_at)
    if column == "due":
        return _when_key(row.issue.due_at)
    if column == "sprint":
        return ((row.sprint_name or "").casefold(),)
    if column == "occurrence":
        return _when_key(row.issue.occurrence_on)
    if column == "completed":
        return _when_key(row.completed_at)
    return (
        _STATUS_ORDER.get(
            row.issue.status,
            _STATUS_VALUES.get(row.issue.status, 99),
        ),
    )


def _when_key(value: datetime | date | None) -> tuple[int, str]:
    if value is None:
        return (1, "")
    return (0, value.isoformat())


def _sort_keep(request: Request, key: str) -> tuple[tuple[str, str], ...]:
    column = request.query_params.get(f"{key}_sort", "")
    direction = request.query_params.get(f"{key}_dir", "")
    if column not in _SORT_COLUMNS:
        return ()
    kept = [(f"{key}_sort", column)]
    if direction in {"asc", "desc"}:
        kept.append((f"{key}_dir", direction))
    return tuple(kept)


def _column_sorts(request: Request, key: str) -> dict[str, ColumnSort]:
    current = request.query_params.get(f"{key}_sort", "")
    direction = request.query_params.get(f"{key}_dir", "asc")
    sorts: dict[str, ColumnSort] = {}
    for column in _SORT_COLUMNS:
        next_dir = "desc" if current == column and direction == "asc" else "asc"
        params = [
            (name, value)
            for name, value in request.query_params.multi_items()
            if name not in {f"{key}_sort", f"{key}_dir", f"{key}_page"}
        ]
        params.append((f"{key}_sort", column))
        params.append((f"{key}_dir", next_dir))
        params.append((f"{key}_page", "1"))
        aria = "none"
        if current == column:
            aria = "descending" if direction == "desc" else "ascending"
        sorts[column] = ColumnSort(href=f"/?{urlencode(params)}", aria=aria)
    return sorts


def _query_int(request: Request, name: str, default: int) -> int:
    from fastapi.exceptions import RequestValidationError

    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RequestValidationError(
            [
                {
                    "type": "int_parsing",
                    "loc": ("query", name),
                    "msg": "Input should be a valid integer",
                    "input": raw,
                }
            ]
        ) from exc
