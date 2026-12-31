"""Saved home widgets for the signed-in person."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from keel.db.models.user import utc_now
from keel.db.models.widget import HomeWidgetSeed, UserWidget
from keel.domain.errors import InvalidWidgetError, NotFoundError, PermissionDeniedError
from keel.domain.widget import (
    DEFAULT_CHART_LAYOUT,
    DEFAULT_INBOX_LAYOUT,
    INBOX_WIDGET_TITLES,
    INBOX_WIDGET_TYPES,
    clean_layout,
    clean_refresh_seconds,
    clean_row_limit,
    clean_sql,
    clean_title,
    clean_widget_type,
    configuration_payload,
    dump_json,
    is_chart_widget,
    is_inbox_widget,
    is_sql_widget,
    parse_configuration,
    parse_layout,
)
from keel.services.access import DENIED, Access
from keel.services.widget_crypto import decrypt_sql, encrypt_sql
from keel.settings import KeelSettings


@dataclass(frozen=True)
class WidgetView:
    id: int
    widget_type: str
    title: str
    sql: str
    row_limit: int | None
    refresh_seconds: int
    position: int
    layout: dict[str, int]
    created_at: datetime
    updated_at: datetime


def ensure_default_widgets(session: Session, user_id: int) -> None:
    """Write the ten inbox widgets once. A later delete-all stays empty."""
    if session.get(HomeWidgetSeed, user_id) is not None:
        return
    existing = list(
        session.scalars(
            select(UserWidget)
            .where(UserWidget.user_id == user_id)
            .order_by(UserWidget.position, UserWidget.id),
        ).all(),
    )
    owned_types = {row.widget_type for row in existing}
    shift = len(INBOX_WIDGET_TYPES)
    for row in existing:
        row.position += shift
    now = utc_now()
    for index, widget_type in enumerate(INBOX_WIDGET_TYPES):
        if widget_type in owned_types:
            continue
        session.add(
            UserWidget(
                user_id=user_id,
                widget_type=widget_type,
                title=INBOX_WIDGET_TITLES[widget_type],
                sql_encrypted="",
                configuration="{}",
                position=index,
                layout=dump_json(DEFAULT_INBOX_LAYOUT),
                created_at=now,
                updated_at=now,
            ),
        )
    session.add(HomeWidgetSeed(user_id=user_id))
    session.flush()
    _resequence(session, user_id)


def list_widgets(
    session: Session,
    user_id: int,
    settings: KeelSettings,
) -> list[WidgetView]:
    ensure_default_widgets(session, user_id)
    rows = session.scalars(
        select(UserWidget)
        .where(UserWidget.user_id == user_id)
        .order_by(UserWidget.position, UserWidget.id),
    ).all()
    return [_view(row, settings) for row in rows]


def get_widget(
    session: Session,
    user_id: int,
    widget_id: int,
    settings: KeelSettings,
) -> WidgetView:
    return _view(_owned(session, user_id, widget_id), settings)


def missing_inbox_types(session: Session, user_id: int) -> list[tuple[str, str]]:
    ensure_default_widgets(session, user_id)
    owned = {
        row.widget_type
        for row in session.scalars(
            select(UserWidget).where(UserWidget.user_id == user_id),
        ).all()
    }
    return [
        (key, INBOX_WIDGET_TITLES[key])
        for key in INBOX_WIDGET_TYPES
        if key not in owned
    ]


def create_widget(
    session: Session,
    access: Access,
    settings: KeelSettings,
    *,
    widget_type: str,
    title: str,
    sql: str = "",
    row_limit: int | None = None,
    refresh_seconds: int = 0,
    layout: dict[str, Any] | None = None,
) -> WidgetView:
    user_id = _require_user(access)
    ensure_default_widgets(session, user_id)
    try:
        kind = clean_widget_type(widget_type)
        if is_inbox_widget(kind):
            cleaned_title = clean_title(title or INBOX_WIDGET_TITLES[kind])
            cleaned_sql = ""
            cleaned_limit = None
            cleaned_refresh = 0
            cleaned_layout = clean_layout(layout or DEFAULT_INBOX_LAYOUT)
            _refuse_duplicate_inbox(session, user_id, kind)
        else:
            _require_query(access)
            cleaned_title = clean_title(title)
            cleaned_sql = clean_sql(sql)
            cleaned_limit = clean_row_limit(row_limit)
            cleaned_refresh = clean_refresh_seconds(refresh_seconds)
            default_layout = DEFAULT_CHART_LAYOUT if is_chart_widget(kind) else None
            cleaned_layout = clean_layout(layout or default_layout)
    except ValueError as exc:
        raise InvalidWidgetError(_invalid_message(str(exc))) from exc
    widget = UserWidget(
        user_id=user_id,
        widget_type=kind,
        title=cleaned_title,
        sql_encrypted=(
            encrypt_sql(settings, cleaned_sql) if is_sql_widget(kind) else ""
        ),
        configuration=dump_json(
            configuration_payload(
                row_limit=cleaned_limit,
                refresh_seconds=cleaned_refresh,
            ),
        ),
        position=_next_position(session, user_id),
        layout=dump_json(cleaned_layout),
    )
    session.add(widget)
    session.flush()
    return _view(widget, settings)


def update_widget(
    session: Session,
    access: Access,
    settings: KeelSettings,
    widget_id: int,
    *,
    title: str | None = None,
    sql: str | None = None,
    row_limit: int | None | object = ...,
    refresh_seconds: int | None = None,
    layout: dict[str, Any] | None = None,
    position: int | None = None,
) -> WidgetView:
    user_id = _require_user(access)
    widget = _owned(session, user_id, widget_id)
    if is_sql_widget(widget.widget_type):
        _require_query(access)
    try:
        if title is not None:
            widget.title = clean_title(title)
        if is_sql_widget(widget.widget_type):
            if sql is not None:
                widget.sql_encrypted = encrypt_sql(settings, clean_sql(sql))
            config = parse_configuration(widget.configuration)
            if row_limit is not ...:
                if row_limit is not None and not isinstance(row_limit, int):
                    raise ValueError("row_limit")
                config["row_limit"] = clean_row_limit(row_limit)
            if refresh_seconds is not None:
                config["refresh_seconds"] = clean_refresh_seconds(refresh_seconds)
            widget.configuration = dump_json(config)
        elif sql:
            raise ValueError("sql")
        if layout is not None:
            widget.layout = dump_json(clean_layout(layout))
        if position is not None:
            if position < 0:
                raise ValueError("position")
            widget.position = position
    except ValueError as exc:
        raise InvalidWidgetError(_invalid_message(str(exc))) from exc
    widget.updated_at = utc_now()
    session.flush()
    return _view(widget, settings)


def delete_widget(session: Session, user_id: int, widget_id: int) -> None:
    widget = _owned(session, user_id, widget_id)
    session.delete(widget)
    session.flush()
    _resequence(session, user_id)


def reorder_widgets(
    session: Session,
    user_id: int,
    ids: list[int],
    settings: KeelSettings,
) -> list[WidgetView]:
    ensure_default_widgets(session, user_id)
    rows = list(
        session.scalars(
            select(UserWidget)
            .where(UserWidget.user_id == user_id)
            .order_by(UserWidget.position, UserWidget.id),
        ).all(),
    )
    owned = {row.id: row for row in rows}
    if set(ids) != set(owned) or len(ids) != len(owned):
        raise InvalidWidgetError("The widget order must name every saved widget once.")
    for index, widget_id in enumerate(ids):
        owned[widget_id].position = index
        owned[widget_id].updated_at = utc_now()
    session.flush()
    return list_widgets(session, user_id, settings)


def move_widget(
    session: Session,
    user_id: int,
    widget_id: int,
    direction: str,
    settings: KeelSettings,
) -> list[WidgetView]:
    rows = list_widgets(session, user_id, settings)
    ids = [row.id for row in rows]
    if widget_id not in ids:
        raise NotFoundError(f"No widget with id {widget_id}.")
    index = ids.index(widget_id)
    if direction == "up" and index > 0:
        ids[index - 1], ids[index] = ids[index], ids[index - 1]
    elif direction == "down" and index < len(ids) - 1:
        ids[index + 1], ids[index] = ids[index], ids[index + 1]
    elif direction not in {"up", "down"}:
        raise InvalidWidgetError("Move a widget up or down.")
    return reorder_widgets(session, user_id, ids, settings)


def resize_widget(
    session: Session,
    access: Access,
    settings: KeelSettings,
    widget_id: int,
    *,
    width: int | None = None,
    height: int | None = None,
) -> WidgetView:
    current = get_widget(session, _require_user(access), widget_id, settings)
    layout = dict(current.layout)
    if width is not None:
        layout["width"] = width
    if height is not None:
        layout["height"] = height
    return update_widget(
        session,
        access,
        settings,
        widget_id,
        layout=layout,
    )


def _owned(session: Session, user_id: int, widget_id: int) -> UserWidget:
    widget = session.get(UserWidget, widget_id)
    if widget is None or widget.user_id != user_id:
        raise NotFoundError(f"No widget with id {widget_id}.")
    return widget


def _view(widget: UserWidget, settings: KeelSettings) -> WidgetView:
    config = parse_configuration(widget.configuration)
    refresh = config["refresh_seconds"]
    sql = ""
    if is_sql_widget(widget.widget_type):
        sql = decrypt_sql(settings, widget.sql_encrypted)
    return WidgetView(
        id=widget.id,
        widget_type=widget.widget_type,
        title=widget.title,
        sql=sql,
        row_limit=config["row_limit"],
        refresh_seconds=0 if refresh is None else refresh,
        position=widget.position,
        layout=parse_layout(widget.layout),
        created_at=widget.created_at,
        updated_at=widget.updated_at,
    )


def _next_position(session: Session, user_id: int) -> int:
    current = session.scalar(
        select(func.max(UserWidget.position)).where(UserWidget.user_id == user_id),
    )
    if current is None:
        return 0
    return int(current) + 1


def _resequence(session: Session, user_id: int) -> None:
    rows = session.scalars(
        select(UserWidget)
        .where(UserWidget.user_id == user_id)
        .order_by(UserWidget.position, UserWidget.id),
    ).all()
    for index, row in enumerate(rows):
        row.position = index
    session.flush()


def _refuse_duplicate_inbox(session: Session, user_id: int, widget_type: str) -> None:
    existing = session.scalar(
        select(UserWidget.id).where(
            UserWidget.user_id == user_id,
            UserWidget.widget_type == widget_type,
        ),
    )
    if existing is not None:
        raise InvalidWidgetError("That inbox widget is already on the home page.")


def _require_user(access: Access) -> int:
    if access.user_id is None:
        raise PermissionDeniedError(DENIED)
    return access.user_id


def _require_query(access: Access) -> None:
    if not access.allows("run_query"):
        raise PermissionDeniedError(DENIED)


def _invalid_message(kind: str) -> str:
    messages = {
        "title": "Give the widget a title of at most 200 characters.",
        "type": "Choose a supported widget type.",
        "sql": "Enter one SQL command for this widget.",
        "row_limit": "Row limit must be between 1 and 500, or left blank.",
        "refresh": "Auto-refresh must be off, or between 15 and 3600 seconds.",
        "layout": "Widget size must be 1 or 2.",
        "configuration": "The widget configuration could not be read.",
        "position": "Widget position must be zero or greater.",
    }
    return messages.get(kind, "The widget could not be saved.")
