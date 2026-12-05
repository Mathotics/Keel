"""Apply a limit and offset to a list statement, and count its rows."""

from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


def window(stmt: Select[Any], *, limit: int | None, offset: int) -> Select[Any]:
    if offset:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    return stmt


def count_rows(session: Session, stmt: Select[Any]) -> int:
    counted = stmt.order_by(None)
    total = session.scalar(select(func.count()).select_from(counted.subquery()))
    return int(total or 0)
