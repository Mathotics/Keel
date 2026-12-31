"""Rules for a saved home widget.

Nothing here opens a database or encrypts SQL. The service stores the command
and the page renders the rows.
"""

from __future__ import annotations

import json
from typing import Any

WIDGET_SQL_TABLE = "sql_table"
WIDGET_SQL_PIE = "sql_pie"
WIDGET_SQL_BAR = "sql_bar"
WIDGET_SQL_LINE = "sql_line"
SQL_WIDGET_TYPES: frozenset[str] = frozenset(
    {WIDGET_SQL_TABLE, WIDGET_SQL_PIE, WIDGET_SQL_BAR, WIDGET_SQL_LINE},
)
CHART_WIDGET_TYPES: frozenset[str] = frozenset(
    {WIDGET_SQL_PIE, WIDGET_SQL_BAR, WIDGET_SQL_LINE},
)
SQL_WIDGET_CHOICES: tuple[tuple[str, str], ...] = (
    (WIDGET_SQL_TABLE, "SQL Query Table"),
    (WIDGET_SQL_PIE, "Pie Chart"),
    (WIDGET_SQL_BAR, "Bar Chart"),
    (WIDGET_SQL_LINE, "Line Chart"),
)
INBOX_WIDGETS: tuple[tuple[str, str, str | None], ...] = (
    ("now", "Now", "due"),
    ("due", "Due or overdue", "due"),
    ("week", "Due this week", "due"),
    ("month", "Due this month", "due"),
    ("starting", "Starting or started", None),
    ("assigned", "Assigned to me", None),
    ("blocked", "Blocked", None),
    ("sprint", "In the active sprint", "sprint"),
    ("waiting", "Waiting this cycle", "occurrence"),
    ("completed", "Completed today", "completed"),
)
INBOX_WIDGET_TYPES: tuple[str, ...] = tuple(
    key for key, _title, _extra in INBOX_WIDGETS
)
INBOX_WIDGET_TITLES = {key: title for key, title, _extra in INBOX_WIDGETS}
INBOX_WIDGET_EXTRAS = {key: extra for key, _title, extra in INBOX_WIDGETS}
WIDGET_TYPES: frozenset[str] = frozenset({*SQL_WIDGET_TYPES, *INBOX_WIDGET_TYPES})
DEFAULT_CHART_LAYOUT: dict[str, int] = {"width": 2, "height": 2}
MAX_TITLE_LENGTH = 200
MAX_SQL_LENGTH = 20_000
MIN_ROW_LIMIT = 1
MAX_ROW_LIMIT = 500
MIN_REFRESH_SECONDS = 0
MAX_REFRESH_SECONDS = 3600
MIN_SPAN = 1
MAX_SPAN = 2
DEFAULT_LAYOUT: dict[str, int] = {"width": 1, "height": 1}
DEFAULT_INBOX_LAYOUT: dict[str, int] = {"width": 2, "height": 1}


def is_inbox_widget(widget_type: str) -> bool:
    return widget_type in INBOX_WIDGET_TITLES


def is_sql_widget(widget_type: str) -> bool:
    return widget_type in SQL_WIDGET_TYPES


def is_chart_widget(widget_type: str) -> bool:
    return widget_type in CHART_WIDGET_TYPES


def clean_title(title: str) -> str:
    cleaned = " ".join(title.split())
    if not cleaned:
        raise ValueError("title")
    if len(cleaned) > MAX_TITLE_LENGTH:
        raise ValueError("title")
    return cleaned


def clean_widget_type(widget_type: str) -> str:
    cleaned = widget_type.strip()
    if cleaned not in WIDGET_TYPES:
        raise ValueError("type")
    return cleaned


def clean_sql(sql: str) -> str:
    cleaned = sql.strip()
    if not cleaned:
        raise ValueError("sql")
    if len(cleaned) > MAX_SQL_LENGTH:
        raise ValueError("sql")
    return cleaned


def clean_row_limit(value: int | None) -> int | None:
    if value is None:
        return None
    if value < MIN_ROW_LIMIT or value > MAX_ROW_LIMIT:
        raise ValueError("row_limit")
    return value


def clean_refresh_seconds(value: int | None) -> int:
    if value is None:
        return 0
    if value < MIN_REFRESH_SECONDS or value > MAX_REFRESH_SECONDS:
        raise ValueError("refresh")
    if value != 0 and value < 15:
        raise ValueError("refresh")
    return value


def clean_layout(layout: dict[str, Any] | None) -> dict[str, int]:
    source = layout or {}
    width = _span(source.get("width", DEFAULT_LAYOUT["width"]))
    height = _span(source.get("height", DEFAULT_LAYOUT["height"]))
    return {"width": width, "height": height}


def configuration_payload(
    *,
    row_limit: int | None,
    refresh_seconds: int,
) -> dict[str, int | None]:
    return {"row_limit": row_limit, "refresh_seconds": refresh_seconds}


def parse_configuration(raw: str) -> dict[str, int | None]:
    try:
        loaded = json.loads(raw) if raw else {}
    except json.JSONDecodeError as exc:
        raise ValueError("configuration") from exc
    if not isinstance(loaded, dict):
        raise ValueError("configuration")
    row_limit = loaded.get("row_limit")
    refresh = loaded.get("refresh_seconds", 0)
    if row_limit is not None and not isinstance(row_limit, int):
        raise ValueError("row_limit")
    if not isinstance(refresh, int):
        raise ValueError("refresh")
    return configuration_payload(
        row_limit=clean_row_limit(row_limit),
        refresh_seconds=clean_refresh_seconds(refresh),
    )


def parse_layout(raw: str) -> dict[str, int]:
    try:
        loaded = json.loads(raw) if raw else {}
    except json.JSONDecodeError as exc:
        raise ValueError("layout") from exc
    if not isinstance(loaded, dict):
        raise ValueError("layout")
    return clean_layout(loaded)


def dump_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def _span(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError("layout")
    if value < MIN_SPAN or value > MAX_SPAN:
        raise ValueError("layout")
    return value
