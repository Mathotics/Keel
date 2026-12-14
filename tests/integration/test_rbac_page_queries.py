from collections.abc import Callable

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.integration.conftest import TEST_PASSWORD


def _statements(engine: Engine, run: Callable[[], object]) -> list[str]:
    statements: list[str] = []

    def capture(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if statement.strip().upper() in {
            "BEGIN",
            "BEGIN IMMEDIATE",
            "COMMIT",
            "ROLLBACK",
        }:
            return
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        run()
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    return statements


def _person(client: TestClient, name: str) -> None:
    created = client.post(
        "/api/v1/users",
        json={
            "display_name": name,
            "password": TEST_PASSWORD,
            "email": f"{name.lower()}@example.com",
        },
    )
    assert created.status_code == 201, created.text


def test_rbac_pages_do_not_query_once_per_person(
    client: TestClient,
    app: FastAPI,
) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    )
    assert project.status_code == 201, project.text
    _person(client, "Ada")
    engine = app.state.engine
    assert isinstance(engine, Engine)
    few_global = _statements(engine, lambda: client.get("/admin/access"))
    few_project = _statements(engine, lambda: client.get("/projects/KEEL/access"))
    for name in ("Grace", "Lin", "Kay"):
        _person(client, name)
    many_global = _statements(engine, lambda: client.get("/admin/access"))
    many_project = _statements(engine, lambda: client.get("/projects/KEEL/access"))
    assert len(few_global) == len(many_global)
    assert len(few_project) == len(many_project)
    assert "Ada" in client.get("/admin/access").text
    assert "Kay" in client.get("/projects/KEEL/access").text
