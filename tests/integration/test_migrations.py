from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from keel import cli
from keel.app import create_app
from keel.db.engine import create_db_engine
from keel.settings import KeelSettings

OWNER_PASSWORD = "owner-password-1"


@pytest.fixture
def migrated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> KeelSettings:
    url = f"sqlite+pysqlite:///{(tmp_path / 'migrated.db').as_posix()}"
    settings = KeelSettings(_env_file=None, database_url=url, default_user="Owner")
    monkeypatch.setattr("keel.cli.get_settings", lambda: settings)
    cli.main(["db", "upgrade"])
    return settings


def _sign_in(client: TestClient) -> None:
    assert (
        cli.main(["users", "set-password", "Owner", "--password", OWNER_PASSWORD]) == 0
    )
    signed = client.post(
        "/login",
        data={"username": "Owner", "password": OWNER_PASSWORD},
        follow_redirects=False,
    )
    assert signed.status_code == 303


def test_the_app_runs_on_a_migrated_database(migrated: KeelSettings) -> None:
    """The path a real install takes: keel db upgrade, then keel serve."""
    with TestClient(create_app(migrated)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        _sign_in(client)
        assert client.get("/").status_code == 200
        assert [u["display_name"] for u in client.get("/api/v1/users").json()] == [
            "Owner"
        ]


def test_migrations_and_models_agree(migrated: KeelSettings) -> None:
    """A column added to a model without a migration would show up here."""
    engine = create_db_engine(migrated.resolved_database_url())
    try:
        columns = {column["name"] for column in inspect(engine).get_columns("users")}
    finally:
        engine.dispose()
    assert columns == {
        "id",
        "username",
        "display_name",
        "password_hash",
        "email",
        "first_name",
        "last_name",
        "date_of_birth",
        "created_at",
        "updated_at",
    }


def test_issue_migrations_include_due_at(migrated: KeelSettings) -> None:
    engine = create_db_engine(migrated.resolved_database_url())
    try:
        issue_columns = inspect(engine).get_columns("issues")
        columns = {column["name"] for column in issue_columns}
        sprints = {column["name"] for column in inspect(engine).get_columns("sprints")}
        dependencies = {
            column["name"] for column in inspect(engine).get_columns("dependencies")
        }
        comments = {
            column["name"] for column in inspect(engine).get_columns("comments")
        }
        projects = {
            column["name"] for column in inspect(engine).get_columns("projects")
        }
        series_columns = inspect(engine).get_columns("series")
        series = {column["name"] for column in series_columns}
        labels = {column["name"] for column in inspect(engine).get_columns("labels")}
        issue_labels = {
            column["name"] for column in inspect(engine).get_columns("issue_labels")
        }
        history_checks = inspect(engine).get_check_constraints("issue_history")
    finally:
        engine.dispose()
    assert any("definition of done" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert "due_at" in columns
    assert "priority" in columns
    assert "definition_of_done" in columns
    assert "planned_value_cents" in columns
    assert "earned_value_cents" in columns
    assert "actual_cost_cents" in columns
    assert "spent_minutes" in columns
    assert "story_points" in columns
    assert "business_value" in columns
    assert "impact" in columns
    assert "risk_assessment" in columns
    assert "approver_id" in columns
    assert "location" in columns
    assert "target_release" in columns
    assert any("planned value" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'time spent'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'story points'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'business value'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'impact'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'risk assessment'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'approver'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'location'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    assert any("'target release'" in check["sqltext"] for check in history_checks), (
        history_checks
    )
    priority = next(column for column in issue_columns if column["name"] == "priority")
    assert "p4" in str(priority["default"])
    assert "start_at" in columns
    assert "series_id" in columns
    assert "occurrence_on" in columns
    assert "sprint_id" in columns
    assert "created_at" in columns
    assert "updated_at" in columns
    assert sprints >= {
        "id",
        "project_id",
        "name",
        "goal",
        "state",
        "starts_on",
        "ends_on",
        "created_at",
        "completed_at",
    }
    assert dependencies == {
        "id",
        "source_id",
        "target_id",
        "kind",
        "created_at",
    }
    assert comments == {
        "id",
        "issue_id",
        "author_id",
        "body",
        "created_at",
    }
    assert labels == {"id", "name", "created_at"}
    assert issue_labels == {"issue_id", "label_id"}
    assert projects >= {
        "sprint_cadence",
        "sprint_cadence_days",
        "sprint_ahead",
        "auto_sprint_notice",
        "currency",
    }
    assert series >= {
        "id",
        "project_id",
        "title",
        "spawn_mode",
        "look_ahead_n",
        "freq",
        "starts_on",
        "start_offset_days",
        "due_offset_days",
        "start_minute_of_day",
        "due_minute_of_day",
        "priority",
    }
    series_priority = next(
        column for column in series_columns if column["name"] == "priority"
    )
    assert "p4" in str(series_priority["default"])


def test_notification_tables_come_from_migrations(migrated: KeelSettings) -> None:
    engine = create_db_engine(migrated.resolved_database_url())
    try:
        notices = {column["name"] for column in inspect(engine).get_columns("notices")}
        preferences = {
            column["name"]
            for column in inspect(engine).get_columns("notification_preferences")
        }
        devices = {
            column["name"] for column in inspect(engine).get_columns("phone_devices")
        }
        topics = {
            column["name"] for column in inspect(engine).get_columns("phone_topics")
        }
    finally:
        engine.dispose()
    assert notices == {
        "id",
        "recipient_id",
        "type",
        "actor_id",
        "actor_name",
        "issue_id",
        "issue_key",
        "issue_title",
        "body",
        "email",
        "phone",
        "bell",
        "read_at",
        "created_at",
        "changed_at",
        "deliver_at",
        "email_sent_at",
        "phone_sent_at",
    }
    assert preferences == {"id", "user_id", "type", "email", "phone", "bell"}
    assert devices == {"id", "user_id", "token", "created_at", "updated_at"}
    assert topics == {"user_id", "topic"}


def test_seeding_is_idempotent_across_restarts(migrated: KeelSettings) -> None:
    for _ in range(2):
        with TestClient(create_app(migrated)) as client:
            _sign_in(client)
            users = client.get("/api/v1/users").json()
    assert len(users) == 1
