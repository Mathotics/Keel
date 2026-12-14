import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from keel.db import engine as engine_module
from keel.services import notifications as notification_service
from keel.settings import KeelSettings


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> KeelSettings:
    """A file database. A shared-cache memory database locks by table, not by file."""
    monkeypatch.setattr(engine_module, "BUSY_TIMEOUT_MS", 1000)
    return KeelSettings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{(tmp_path / 'keel.db').as_posix()}",
        default_user="Tester",
        public_url="http://keel.test",
    )


def test_a_slow_poll_does_not_fail_the_poll_beside_it(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inside = threading.Event()
    count = notification_service.count_notices

    def slow_count(session: Session, recipient_id: int) -> int:
        inside.set()
        time.sleep(0.5)
        return count(session, recipient_id)

    monkeypatch.setattr(notification_service, "count_notices", slow_count)
    statuses: list[int] = []
    failures: list[BaseException] = []

    def first_poll() -> None:
        try:
            statuses.append(client.get("/api/v1/notifications").status_code)
        except BaseException as exc:
            failures.append(exc)

    first = threading.Thread(target=first_poll)
    first.start()
    assert inside.wait(timeout=5)
    second = client.get("/api/v1/reminders/schedule")
    first.join()
    assert failures == []
    assert second.status_code == 200, second.text
    assert statuses == [200]


def test_a_request_never_queries_on_the_event_loop(client: TestClient) -> None:
    portal = client.portal
    assert portal is not None
    loop_thread = portal.call(threading.get_ident)
    engine = client.app.state.engine  # type: ignore[attr-defined]
    assert isinstance(engine, Engine)
    query_threads: set[int] = set()

    def note(*_args: object) -> None:
        query_threads.add(threading.get_ident())

    event.listen(engine, "before_cursor_execute", note)
    try:
        assert client.get("/api/v1/notifications").status_code == 200
        assert client.get("/").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", note)
    assert query_threads
    assert loop_thread not in query_threads
