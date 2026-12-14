from collections.abc import Sequence

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from keel.db.models import User
from keel.services import auth as auth_service
from keel.services import users as user_service
from tests.integration.conftest import TEST_PASSWORD


def test_the_home_page_resolves_the_caller_once(
    client: TestClient,
    app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lookups = {"count": 0}
    listed = {"count": 0}
    session_lookup = auth_service.user_for_session
    token_lookup = auth_service.user_for_api_token
    list_people = user_service.list_users

    def count_session(
        session: Session,
        raw_token: str,
        *,
        touch: bool = True,
    ) -> User | None:
        lookups["count"] += 1
        return session_lookup(session, raw_token, touch=touch)

    def count_token(
        session: Session,
        raw_token: str,
        *,
        touch: bool = True,
    ) -> User | None:
        lookups["count"] += 1
        return token_lookup(session, raw_token, touch=touch)

    def count_list(
        session: Session,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> Sequence[User]:
        listed["count"] += 1
        return list_people(session, limit=limit, offset=offset)

    monkeypatch.setattr(auth_service, "user_for_session", count_session)
    monkeypatch.setattr(auth_service, "user_for_api_token", count_token)
    monkeypatch.setattr(user_service, "list_users", count_list)
    engine = app.state.engine
    assert isinstance(engine, Engine)
    statements: list[str] = []

    def capture(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        # BEGIN IMMEDIATE is how the engine takes the write lock. It is not
        # another query.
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
        page = client.get("/")
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert page.status_code == 200
    assert lookups["count"] == 1
    assert listed["count"] == 0
    assert len(statements) == 14, "\n".join(statements)


def test_a_project_page_names_the_assignee_without_listing_every_user(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    listed = {"count": 0}
    list_people = user_service.list_users

    def count_list(
        session: Session,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> Sequence[User]:
        listed["count"] += 1
        return list_people(session, limit=limit, offset=offset)

    monkeypatch.setattr(user_service, "list_users", count_list)
    ada = client.post(
        "/api/v1/users",
        json={
            "display_name": "Ada Lovelace",
            "password": TEST_PASSWORD,
            "email": "ada@example.com",
        },
    ).json()
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    created = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Named", "assignee_id": ada["id"]},
    )
    assert created.status_code == 201
    listed["count"] = 0
    page = client.get("/projects/KEEL")
    assert page.status_code == 200
    assert "Ada Lovelace" in page.text
    assert listed["count"] == 0
