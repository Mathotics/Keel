"""Home widget cards: saved configuration plus the current query result."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from keel.domain.errors import DomainError, PermissionDeniedError, WidgetKeyError
from keel.services import query as query_service
from keel.services import widgets as widget_service
from keel.services.access import Access
from keel.services.query import QueryResult
from keel.services.widgets import WidgetView
from keel.settings import KeelSettings


@dataclass(frozen=True)
class WidgetCard:
    widget: WidgetView
    result: QueryResult | None
    error: str
    rows: tuple[tuple[object, ...], ...]


def home_cards(
    session: Session,
    access: Access,
    settings: KeelSettings,
) -> list[WidgetCard]:
    if access.user_id is None:
        return []
    cards: list[WidgetCard] = []
    for widget in widget_service.list_widgets(session, access.user_id, settings):
        cards.append(run_card(session, access, settings, widget))
    return cards


def run_card(
    session: Session,
    access: Access,
    settings: KeelSettings,
    widget: WidgetView,
) -> WidgetCard:
    if not access.allows("run_query"):
        return WidgetCard(
            widget=widget,
            result=None,
            error="Run SQL queries is required to refresh this widget.",
            rows=(),
        )
    try:
        result = query_service.run_query(session, access, widget.sql, settings)
    except (DomainError, PermissionDeniedError, WidgetKeyError) as exc:
        message = getattr(exc, "message", str(exc))
        return WidgetCard(widget=widget, result=None, error=message, rows=())
    rows = result.rows
    if widget.row_limit is not None:
        rows = rows[: widget.row_limit]
    return WidgetCard(widget=widget, result=result, error="", rows=rows)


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
