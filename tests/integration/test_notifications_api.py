import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from keel.db.models.phone_device import PhoneDevice
from keel.domain.enums import NotificationType
from keel.services import notifications as notification_service
from keel.services import phone as phone_service
from keel.services import users as user_service
from keel.settings import KeelSettings
from tests.integration.conftest import TEST_PASSWORD


def _grid(
    email_for: NotificationType | None = None,
) -> dict[str, list[dict[str, str | bool]]]:
    return {
        "preferences": [
            {
                "type": item.value,
                "email": item is email_for,
                "phone": False,
                "bell": True,
            }
            for item in NotificationType
        ],
    }


def test_preferences_round_trip_and_default_to_the_bell(client: TestClient) -> None:
    defaults = client.get("/api/v1/notifications/preferences")
    assert defaults.status_code == 200
    assert len(defaults.json()) == len(NotificationType)
    assert all(
        item["bell"] and not item["email"] and not item["phone"]
        for item in defaults.json()
    )

    replaced = client.put(
        "/api/v1/notifications/preferences",
        json=_grid(NotificationType.ASSIGNED),
    )
    assert replaced.status_code == 200
    assigned = next(item for item in replaced.json() if item["type"] == "assigned")
    assert assigned["email"] is True
    comment = next(
        item for item in replaced.json() if item["type"] == "comment_on_created"
    )
    assert comment["email"] is False

    refused = client.put(
        "/api/v1/notifications/preferences",
        json={"preferences": _grid()["preferences"][:6]},
    )
    assert refused.status_code == 422


def test_the_inbox_is_private_to_the_signed_in_person(
    client: TestClient,
    app: FastAPI,
) -> None:
    profile = client.get("/api/v1/profile").json()
    with app.state.session_factory() as session:
        ada_id = user_service.create_user(session, "Ada").id
        mine = notification_service.add_notice(
            session,
            recipient_id=profile["id"],
            notice_type=NotificationType.COMMENT_ON_CREATED,
            actor_id=ada_id,
            actor_name="Ada",
            issue_key="KEEL-1",
            issue_title="Hull",
            body="A note",
        )
        theirs = notification_service.add_notice(
            session,
            recipient_id=ada_id,
            notice_type=NotificationType.ASSIGNED,
            actor_name="Tester",
            issue_key="KEEL-2",
            issue_title="Deck",
        )
        session.commit()
        mine_id = mine.id
        theirs_id = theirs.id

    listed = client.get("/api/v1/notifications")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [mine_id]
    assert listed.json()[0]["issue_key"] == "KEEL-1"
    assert listed.json()[0]["read_at"] is None

    hidden = client.post(f"/api/v1/notifications/{theirs_id}/read")
    assert hidden.status_code == 404
    removed = client.delete(f"/api/v1/notifications/{theirs_id}")
    assert removed.status_code == 404

    opened = client.post(f"/api/v1/notifications/{mine_id}/read")
    assert opened.status_code == 200
    assert opened.json()["read_at"] is not None
    again = client.post(f"/api/v1/notifications/{mine_id}/read")
    assert again.json()["read_at"] == opened.json()["read_at"]

    deleted = client.delete(f"/api/v1/notifications/{mine_id}")
    assert deleted.status_code == 204
    assert client.get("/api/v1/notifications").json() == []

    with app.state.session_factory() as session:
        assert notification_service.list_notices(session, ada_id)[0].id == theirs_id


def test_delete_all_clears_only_the_signed_in_inbox(
    client: TestClient,
    app: FastAPI,
) -> None:
    me = client.get("/api/v1/profile").json()
    with app.state.session_factory() as session:
        ada = user_service.create_user(session, "Ada")
        mine = notification_service.add_notice(
            session,
            recipient_id=me["id"],
            notice_type=NotificationType.COMMENT_ON_CREATED,
            actor_name="Tester",
            issue_key="KEEL-1",
            issue_title="Hull",
        )
        notification_service.add_notice(
            session,
            recipient_id=me["id"],
            notice_type=NotificationType.ASSIGNED,
            actor_name="Tester",
            issue_key="KEEL-2",
            issue_title="Deck",
        )
        theirs = notification_service.add_notice(
            session,
            recipient_id=ada.id,
            notice_type=NotificationType.COMMENT_ON_CREATED,
            actor_name="Tester",
            issue_key="KEEL-3",
            issue_title="Mast",
        )
        session.commit()
        ada_id = ada.id
        theirs_id = theirs.id
        mine_id = mine.id

    listed = client.get("/api/v1/notifications")
    assert mine_id in {item["id"] for item in listed.json()}

    cleared = client.delete("/api/v1/notifications")
    assert cleared.status_code == 204
    empty = client.get("/api/v1/notifications")
    assert empty.json() == []
    assert empty.headers["X-Has-Unread"] == "0"

    again = client.delete("/api/v1/notifications")
    assert again.status_code == 204

    with app.state.session_factory() as session:
        remaining = notification_service.list_notices(session, ada_id)
        assert [notice.id for notice in remaining] == [theirs_id]


def test_anonymous_notification_routes_require_sign_in(
    anonymous_client: TestClient,
) -> None:
    assert anonymous_client.get("/api/v1/notifications").status_code == 401
    assert anonymous_client.delete("/api/v1/notifications").status_code == 401
    assert anonymous_client.get("/api/v1/notifications/preferences").status_code == 401
    assert anonymous_client.get("/api/v1/notifications/phone").status_code == 401


def test_the_phone_registers_for_the_configured_provider(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        phone_service,
        "get_settings",
        lambda: KeelSettings(
            _env_file=None,
            push_provider="ntfy",
            ntfy_base_url="http://ntfy.local",
        ),
    )
    quiet = client.get("/api/v1/notifications/phone")
    assert quiet.status_code == 200
    assert quiet.json()["provider"] == "ntfy"
    assert quiet.json()["subscribe_url"].startswith("http://ntfy.local/")

    monkeypatch.setattr(
        phone_service,
        "get_settings",
        lambda: KeelSettings(_env_file=None, push_provider="fcm"),
    )
    firebase = client.get("/api/v1/notifications/phone")
    assert firebase.json() == {"provider": "fcm", "subscribe_url": None}
    saved = client.put(
        "/api/v1/notifications/phone/token",
        json={"token": "phone-a"},
    )
    assert saved.status_code == 204
    again = client.put(
        "/api/v1/notifications/phone/token",
        json={"token": "phone-a"},
    )
    assert again.status_code == 204
    removed = client.request(
        "DELETE",
        "/api/v1/notifications/phone/token",
        json={"token": "phone-a"},
    )
    assert removed.status_code == 204


def test_another_person_cannot_take_a_registered_phone(
    app: FastAPI,
    client: TestClient,
) -> None:
    saved = client.put(
        "/api/v1/notifications/phone/token",
        json={"token": "shared-phone"},
    )
    assert saved.status_code == 204
    owner_id = client.get("/api/v1/profile").json()["id"]
    created = client.post(
        "/api/v1/users",
        json={
            "display_name": "Ada",
            "password": TEST_PASSWORD,
            "email": "ada-phone@example.com",
        },
    )
    assert created.status_code == 201
    client.post("/logout", follow_redirects=False)
    signed = client.post(
        "/login",
        data={"username": "Ada", "password": TEST_PASSWORD},
        follow_redirects=False,
    )
    assert signed.status_code == 303
    stolen = client.put(
        "/api/v1/notifications/phone/token",
        json={"token": "shared-phone"},
    )
    assert stolen.status_code == 422
    assert stolen.json()["detail"]["code"] == "notification.invalid"
    with app.state.session_factory() as session:
        device = session.scalar(
            select(PhoneDevice).where(PhoneDevice.token == "shared-phone")
        )
        assert device is not None
        assert device.user_id == owner_id
