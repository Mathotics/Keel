"""Home stays the same cost when the database holds other people's work."""

from time import perf_counter

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, insert
from sqlalchemy.engine import Engine

from keel.db.models import Issue
from keel.db.models.user import utc_now
from keel.domain.enums import (
    IssueType,
    RecurrenceFreq,
    SeriesSpawnMode,
    SeriesSprintBasis,
)
from keel.services import projects as project_service
from keel.services import series as series_service
from keel.services import users as user_service

ISSUES = 1_000
USERS = 50
SERIES = 20
_SKIP = {"BEGIN", "BEGIN IMMEDIATE", "COMMIT", "ROLLBACK"}


def _measure(client: TestClient, engine: Engine) -> tuple[int, float]:
    statements: list[str] = []

    def capture(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement.strip().upper() not in _SKIP:
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    started = perf_counter()
    try:
        page = client.get("/")
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    elapsed = perf_counter() - started
    assert page.status_code == 200
    return len(statements), elapsed


def test_the_home_page_stays_flat_as_other_work_grows(
    client: TestClient,
    app: FastAPI,
) -> None:
    engine = app.state.engine
    assert isinstance(engine, Engine)
    small_count, _small_time = _measure(client, engine)

    moment = utc_now()
    with app.state.session_factory() as session:
        bulk = project_service.create_project(session, "BULK", "Bulk")
        bench = project_service.create_project(session, "SER", "Series")
        for index in range(USERS):
            user_service.create_user(session, f"Person {index}")
        session.execute(
            insert(Issue),
            [
                {
                    "project_id": bulk.id,
                    "number": number,
                    "type": "story",
                    "title": f"Bulk {number}",
                    "description": "",
                    "definition_of_done": "",
                    "location": "",
                    "status": "todo",
                    "priority": "p4",
                    "created_at": moment,
                    "updated_at": moment,
                }
                for number in range(1, ISSUES + 1)
            ],
        )
        for index in range(SERIES):
            series_service.create_series(
                session,
                bench.id,
                title=f"Series {index}",
                type=IssueType.STORY,
                spawn_mode=SeriesSpawnMode.AFTER_CLOSED,
                sprint_basis=SeriesSprintBasis.DUE_ON,
                freq=RecurrenceFreq.WEEKLY,
                starts_on=moment.date(),
                weekdays=(moment.weekday(),),
                today=moment.date(),
            )
        session.commit()

    large_count, large_time = _measure(client, engine)
    assert large_count == small_count, large_count - small_count
    assert large_time < 1.0, f"home took {large_time:.3f}s"
