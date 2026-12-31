"""Run one read-only SQL command against the rows the caller may see."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from keel.domain.access import Permission
from keel.domain.errors import (
    QueryInvalidError,
    QueryMultipleStatementsError,
    QueryNotReadOnlyError,
    QuerySecretColumnError,
    QueryTimeoutError,
)
from keel.domain.query import (
    ADMIN_TABLES,
    asks_for_secret,
    asks_for_table_list,
    is_secret_column,
    is_sensitive_table,
    one_read_command,
)
from keel.services.access import Access, project_ids_holding
from keel.settings import KeelSettings

_SHADOW_SUFFIXES = ("_data", "_idx", "_docsize", "_config", "_content")
_FTS_TABLES = frozenset(
    {
        "issue_search",
        "comment_search",
        "project_search",
        "sprint_search",
        "user_search",
        "request_log_search",
    },
)
_ALLOWED_ACTIONS = frozenset(
    {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE,
    },
)


@dataclass(frozen=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    omitted: bool
    truncated: bool


@dataclass(frozen=True)
class SchemaColumn:
    name: str
    type: str


@dataclass(frozen=True)
class SchemaTable:
    name: str
    columns: tuple[SchemaColumn, ...]


@dataclass(frozen=True)
class _Scope:
    owner: bool
    user_id: int
    listed: frozenset[int] | None
    issues: frozenset[int] | None
    sprints: frozenset[int] | None
    schedules: frozenset[int] | None
    boards: frozenset[int] | None
    links: frozenset[int] | None
    notes: frozenset[int] | None


def visible_schema(session: Session, actor: Access) -> tuple[SchemaTable, ...]:
    """Tables and columns this person may see in the query sidebar."""
    source = _sqlite(session)
    scope = _scope(session, actor)
    tables: list[SchemaTable] = []
    for name, _sql, _kind in _source_tables(source):
        if not _sidebar_table(name, scope):
            continue
        columns = tuple(
            SchemaColumn(name=column, type=col_type)
            for column, col_type in _table_columns(source, name)
            if not is_secret_column(column)
        )
        tables.append(SchemaTable(name=name, columns=columns))
    return tuple(tables)


def run_query(
    session: Session,
    actor: Access,
    sql: str,
    settings: KeelSettings,
) -> QueryResult:
    """Execute one read command and return the rows this person may see."""
    command = _accepted_command(sql)
    source = _sqlite(session)
    scope = _scope(session, actor)
    table_list = asks_for_table_list(command)
    omitted = not scope.owner and _rows_hidden(source, scope, table_list=table_list)
    visible = _snapshot(source, scope, table_list_only=False)
    runner = visible
    try:
        if table_list and not scope.owner:
            runner = _snapshot(source, scope, table_list_only=True)
        columns, visible_rows, _ignored = _execute(
            runner,
            command,
            max_rows=0,
            max_seconds=settings.query_max_seconds,
        )
        truncated = (
            settings.query_max_rows > 0 and len(visible_rows) > settings.query_max_rows
        )
        rows = visible_rows[: settings.query_max_rows] if truncated else visible_rows
        return QueryResult(
            columns=columns,
            rows=rows,
            omitted=omitted,
            truncated=truncated,
        )
    finally:
        visible.close()
        if runner is not visible:
            runner.close()


def _accepted_command(sql: str) -> str:
    try:
        command = one_read_command(sql)
    except ValueError as exc:
        kind = str(exc)
        if kind == "multiple":
            raise QueryMultipleStatementsError(
                "The submission contains more than one command.",
            ) from exc
        raise QueryNotReadOnlyError(
            "The query is not a single read-only command.",
        ) from exc
    if asks_for_secret(command):
        raise QuerySecretColumnError("The query asks for a secret column.")
    return command


def _scope(session: Session, actor: Access) -> _Scope:
    user_id = actor.user_id if actor.user_id is not None else -1
    if actor.is_owner:
        return _Scope(
            owner=True,
            user_id=user_id,
            listed=None,
            issues=None,
            sprints=None,
            schedules=None,
            boards=None,
            links=None,
            notes=None,
        )
    listed: frozenset[int] | None
    if actor.allows(Permission.VIEW_PROJECTS.value):
        listed = None
    else:
        listed = actor.project_ids
    return _Scope(
        owner=False,
        user_id=user_id,
        listed=listed,
        issues=project_ids_holding(session, actor, Permission.VIEW_ISSUES),
        sprints=project_ids_holding(session, actor, Permission.VIEW_SPRINTS),
        schedules=project_ids_holding(session, actor, Permission.VIEW_SCHEDULES),
        boards=project_ids_holding(session, actor, Permission.VIEW_BOARD),
        links=project_ids_holding(session, actor, Permission.VIEW_LINKS),
        notes=project_ids_holding(session, actor, Permission.VIEW_NOTES),
    )


def _sqlite(session: Session) -> sqlite3.Connection:
    bind = session.connection().connection
    dbapi = getattr(bind, "dbapi_connection", None) or getattr(
        bind,
        "driver_connection",
        bind,
    )
    if not isinstance(dbapi, sqlite3.Connection):
        raise QueryInvalidError("The query could not be run.")
    return dbapi


def _rows_hidden(
    source: sqlite3.Connection,
    scope: _Scope,
    *,
    table_list: bool,
) -> bool:
    """True when filtering leaves out any stored row, or any table from a list.

    Worked out from row counts alone, so the caller's SQL never sees a row
    it is not allowed to read.
    """
    for name, _sql, _kind in _source_tables(source):
        if _is_shadow(name):
            continue
        work = name not in ADMIN_TABLES
        if table_list and (not work or not _can_query(name, scope)):
            return True
        if name == "user_widgets":
            where, params = _filter(name, scope)
        else:
            where, params = _filter(name, scope) if work else ("0", ())
        if where == "1":
            continue
        table = _quote(name)
        total = source.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        if not total:
            continue
        if where == "0":
            return True
        kept = source.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {where}",
            params,
        ).fetchone()[0]
        if kept < total:
            return True
    return False


def _snapshot(
    source: sqlite3.Connection,
    scope: _Scope,
    *,
    table_list_only: bool,
) -> sqlite3.Connection:
    memory = sqlite3.connect(":memory:")
    memory.row_factory = sqlite3.Row
    tables = _source_tables(source)
    for name, sql, kind in tables:
        if _is_shadow(name):
            continue
        work = name not in ADMIN_TABLES
        if (
            table_list_only
            and not scope.owner
            and (not work or not _can_query(name, scope))
        ):
            continue
        where = "1"
        params: tuple[object, ...] = ()
        if name == "user_widgets":
            where, params = _filter(name, scope)
        elif scope.owner:
            where, params = "1", ()
        elif not work:
            where, params = "0", ()
        else:
            where, params = _filter(name, scope)
        _copy_table(source, memory, name, sql, kind, where=where, params=params)
    memory.commit()
    return memory


def _source_tables(
    source: sqlite3.Connection,
) -> list[tuple[str, str, str]]:
    rows = source.execute(
        "SELECT name, sql, type FROM sqlite_master "
        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name",
    ).fetchall()
    found: list[tuple[str, str, str]] = []
    for row in rows:
        name = str(row[0])
        sql = str(row[1] or "")
        kind = str(row[2])
        found.append((name, sql, kind))
    return found


def _is_shadow(name: str) -> bool:
    return any(
        name == fts + suffix for fts in _FTS_TABLES for suffix in _SHADOW_SUFFIXES
    )


def _copy_table(
    source: sqlite3.Connection,
    dest: sqlite3.Connection,
    name: str,
    sql: str,
    kind: str,
    *,
    where: str,
    params: tuple[object, ...],
) -> None:
    info_rows = source.execute(f"PRAGMA table_info({_quote(name)})").fetchall()
    columns = [str(row[1]) for row in info_rows]
    readable = [column for column in columns if not is_secret_column(column)]
    if name in _FTS_TABLES and sql:
        dest.execute(sql)
        if where == "0":
            return
        quoted = ", ".join(_quote(column) for column in _fts_columns(source, name))
        source_rows = source.execute(
            f"SELECT rowid, {quoted} FROM {_quote(name)} WHERE {where}",
            params,
        ).fetchall()
        if not source_rows:
            return
        placeholders = ", ".join("?" for _ in range(len(source_rows[0])))
        dest.executemany(
            f"INSERT INTO {_quote(name)}(rowid, {quoted}) VALUES ({placeholders})",
            [tuple(row) for row in source_rows],
        )
        return
    if not columns:
        return
    defs = []
    info = {str(row[1]): row for row in info_rows}
    for column in columns:
        row = info[column]
        col_type = str(row[2] or "")
        defs.append(f"{_quote(column)} {col_type}".rstrip())
    dest.execute(f"CREATE TABLE {_quote(name)} ({', '.join(defs)})")
    if where == "0":
        return
    quoted = ", ".join(_quote(column) for column in readable)
    source_rows = source.execute(
        f"SELECT {quoted} FROM {_quote(name)} WHERE {where}",
        params,
    ).fetchall()
    if not source_rows:
        return
    insert_columns = ", ".join(_quote(column) for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    packed = []
    for row in source_rows:
        values = dict(zip(readable, tuple(row), strict=True))
        packed.append(tuple(values.get(column) for column in columns))
    dest.executemany(
        f"INSERT INTO {_quote(name)} ({insert_columns}) VALUES ({placeholders})",
        packed,
    )


def _fts_columns(source: sqlite3.Connection, name: str) -> list[str]:
    return [
        str(row[1])
        for row in source.execute(f"PRAGMA table_info({_quote(name)})").fetchall()
    ]


def _sidebar_table(name: str, scope: _Scope) -> bool:
    if _is_shadow(name) or name in _FTS_TABLES or is_sensitive_table(name):
        return False
    if name in ADMIN_TABLES and not scope.owner:
        return False
    return _can_query(name, scope)


def _table_columns(
    source: sqlite3.Connection,
    name: str,
) -> list[tuple[str, str]]:
    return [
        (str(row[1]), str(row[2] or ""))
        for row in source.execute(f"PRAGMA table_info({_quote(name)})").fetchall()
    ]


def _can_query(name: str, scope: _Scope) -> bool:
    if scope.owner:
        return True
    if name in {"projects", "project_search"}:
        return True
    if name == "boards":
        return _any(scope.boards)
    if name in {
        "issues",
        "issue_search",
        "issue_history",
        "issue_labels",
        "comments",
        "comment_search",
    }:
        return _any(scope.issues)
    if name in {"sprints", "sprint_search"}:
        return _any(scope.sprints)
    if name in {
        "series",
        "series_items",
        "series_skips",
        "series_labels",
        "series_item_labels",
    }:
        return _any(scope.schedules)
    if name == "dependencies":
        return _any(scope.links)
    if name in {"note_sections", "note_pages", "note_comments"}:
        return _any(scope.notes)
    if name == "labels":
        return _any(scope.issues) or _any(scope.schedules)
    if name == "user_widgets":
        return True
    return False


def _any(ids: frozenset[int] | None) -> bool:
    return ids is None or bool(ids)


def _filter(name: str, scope: _Scope) -> tuple[str, tuple[object, ...]]:
    if name == "projects" or name == "project_search":
        return _in("id" if name == "projects" else "rowid", scope.listed)
    if name == "boards":
        return _in("project_id", scope.boards)
    if name in {"issues", "issue_search"}:
        column = "project_id" if name == "issues" else "rowid"
        if name == "issue_search":
            return _issue_search_filter(scope)
        return _in(column, scope.issues)
    if name in {"issue_history", "issue_labels", "comments", "comment_search"}:
        return _issue_child_filter(name, scope)
    if name == "sprints" or name == "sprint_search":
        return _in("project_id" if name == "sprints" else "rowid", scope.sprints)
    if name in {
        "series",
        "series_items",
        "series_skips",
        "series_labels",
        "series_item_labels",
    }:
        return _series_filter(name, scope)
    if name == "dependencies":
        return _dependency_filter(scope)
    if name in {"note_sections", "note_pages", "note_comments"}:
        return _note_filter(name, scope)
    if name == "labels":
        return _label_filter(scope)
    if name == "user_widgets":
        return "user_id = ?", (scope.user_id,)
    if name in ADMIN_TABLES:
        return "0", ()
    return "0", ()


def _issue_search_filter(scope: _Scope) -> tuple[str, tuple[object, ...]]:
    clause, params = _in("id", scope.issues)
    return f"rowid IN (SELECT id FROM issues WHERE {clause})", params


def _issue_child_filter(
    name: str,
    scope: _Scope,
) -> tuple[str, tuple[object, ...]]:
    clause, params = _in("project_id", scope.issues)
    if name == "comment_search":
        return (
            f"issue_id IN (SELECT id FROM issues WHERE {clause})",
            params,
        )
    issue_column = "issue_id"
    return (
        f"{issue_column} IN (SELECT id FROM issues WHERE {clause})",
        params,
    )


def _series_filter(name: str, scope: _Scope) -> tuple[str, tuple[object, ...]]:
    clause, params = _in("project_id", scope.schedules)
    if name == "series":
        return clause, params
    if name in {"series_items", "series_skips", "series_labels"}:
        return f"series_id IN (SELECT id FROM series WHERE {clause})", params
    return (
        "series_item_id IN (SELECT id FROM series_items WHERE series_id IN "
        f"(SELECT id FROM series WHERE {clause}))",
        params,
    )


def _dependency_filter(scope: _Scope) -> tuple[str, tuple[object, ...]]:
    issue_clause, issue_params = _in("project_id", scope.issues)
    link_clause, link_params = _in("project_id", scope.links)
    sql = (
        "source_id IN (SELECT id FROM issues WHERE "
        f"{issue_clause} AND {link_clause}) AND "
        "target_id IN (SELECT id FROM issues WHERE "
        f"{issue_clause} AND {link_clause})"
    )
    return sql, issue_params + link_params + issue_params + link_params


def _note_filter(name: str, scope: _Scope) -> tuple[str, tuple[object, ...]]:
    clause, params = _in("project_id", scope.notes)
    if name == "note_sections":
        return clause, params
    if name == "note_pages":
        return (
            f"section_id IN (SELECT id FROM note_sections WHERE {clause})",
            params,
        )
    return (
        "page_id IN (SELECT id FROM note_pages WHERE section_id IN "
        f"(SELECT id FROM note_sections WHERE {clause}))",
        params,
    )


def _label_filter(scope: _Scope) -> tuple[str, tuple[object, ...]]:
    issue_clause, issue_params = _in("project_id", scope.issues)
    series_clause, series_params = _in("project_id", scope.schedules)
    sql = (
        "id IN (SELECT label_id FROM issue_labels WHERE issue_id IN "
        f"(SELECT id FROM issues WHERE {issue_clause})) OR "
        "id IN (SELECT label_id FROM series_labels WHERE series_id IN "
        f"(SELECT id FROM series WHERE {series_clause})) OR "
        "id IN (SELECT label_id FROM series_item_labels WHERE series_item_id IN "
        "(SELECT id FROM series_items WHERE series_id IN "
        f"(SELECT id FROM series WHERE {series_clause})))"
    )
    return sql, issue_params + series_params + series_params


def _in(
    column: str,
    ids: frozenset[int] | None,
) -> tuple[str, tuple[object, ...]]:
    if ids is None:
        return "1", ()
    if not ids:
        return "0", ()
    placeholders = ", ".join("?" for _ in ids)
    ordered = tuple(sorted(ids))
    return f"{column} IN ({placeholders})", ordered


def _execute(
    connection: sqlite3.Connection,
    command: str,
    *,
    max_rows: int,
    max_seconds: int,
) -> tuple[tuple[str, ...], tuple[tuple[object, ...], ...], bool]:
    secret_hit = False

    def authorizer(
        action: int,
        arg1: str | None,
        arg2: str | None,
        _dbname: str | None,
        _source: str | None,
    ) -> int:
        nonlocal secret_hit
        if action == sqlite3.SQLITE_READ and is_secret_column(arg2):
            secret_hit = True
            return sqlite3.SQLITE_DENY
        if action in _ALLOWED_ACTIONS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    connection.set_authorizer(authorizer)
    deadline = time.monotonic() + max_seconds if max_seconds > 0 else None

    def progress() -> int:
        if deadline is not None and time.monotonic() > deadline:
            return 1
        return 0

    if deadline is not None:
        connection.set_progress_handler(progress, 1000)
    try:
        cursor = connection.execute(command)
        columns = tuple(column[0] for column in cursor.description or ())
        if any(is_secret_column(name) for name in columns):
            raise QuerySecretColumnError("The query asks for a secret column.")
        limit = max_rows + 1 if max_rows > 0 else None
        fetched = cursor.fetchmany(limit) if limit is not None else cursor.fetchall()
        truncated = max_rows > 0 and len(fetched) > max_rows
        kept = fetched[:max_rows] if truncated else fetched
        rows = tuple(tuple(_cell(value) for value in row) for row in kept)
        return columns, rows, truncated
    except QuerySecretColumnError:
        raise
    except sqlite3.DatabaseError as exc:
        if secret_hit:
            raise QuerySecretColumnError(
                "The query asks for a secret column.",
            ) from exc
        message = str(exc).lower()
        if "interrupt" in message:
            raise QueryTimeoutError(
                "The query exceeded the time maximum.",
            ) from exc
        raise QueryInvalidError("The query could not be run.") from exc
    finally:
        connection.set_authorizer(None)
        connection.set_progress_handler(None, 0)


def _cell(value: object) -> object:
    if isinstance(value, bytes):
        return None
    return value


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'
