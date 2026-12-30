from fastapi.testclient import TestClient
from sqlalchemy import text

ADA_PASSWORD = "ada-password-1"


def _ada(client: TestClient) -> dict[str, object]:
    created = client.post(
        "/api/v1/users",
        json={
            "display_name": "Ada",
            "username": "ada",
            "password": ADA_PASSWORD,
            "email": "ada@example.com",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert isinstance(body, dict)
    return body


def _sign_in(client: TestClient, username: str, password: str) -> None:
    client.post("/logout")
    signed = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    assert signed.status_code == 303, signed.text


def test_owner_can_save_and_list_a_widget(client: TestClient) -> None:
    created = client.post(
        "/api/v1/widgets",
        json={
            "title": "Open issues",
            "sql": "SELECT title FROM issues",
            "row_limit": 10,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["title"] == "Open issues"
    assert body["sql"] == "SELECT title FROM issues"
    listed = client.get("/api/v1/widgets")
    assert listed.status_code == 200
    saved = next(item for item in listed.json() if item["id"] == body["id"])
    assert saved["title"] == "Open issues"
    patched = client.patch(
        f"/api/v1/widgets/{body['id']}",
        json={"title": "Open work", "row_limit": None},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["title"] == "Open work"
    ids = [item["id"] for item in listed.json()]
    ordered = client.put("/api/v1/widgets/order", json={"ids": ids})
    assert ordered.status_code == 200
    deleted = client.delete(f"/api/v1/widgets/{body['id']}")
    assert deleted.status_code == 204
    remaining = client.get("/api/v1/widgets").json()
    assert all(item["id"] != body["id"] for item in remaining)
    assert remaining[0]["widget_type"] == "now"


def test_sql_is_encrypted_at_rest(client: TestClient, app: object) -> None:
    created = client.post(
        "/api/v1/widgets",
        json={"title": "Secret command", "sql": "SELECT title FROM issues"},
    )
    assert created.status_code == 201, created.text
    session_factory = app.state.session_factory  # type: ignore[attr-defined]
    with session_factory() as session:
        stored = session.execute(
            text(
                "SELECT sql_encrypted FROM user_widgets WHERE widget_type = 'sql_table'"
            )
        ).scalar()
    assert stored is not None
    assert "SELECT title FROM issues" not in stored


def test_another_person_cannot_read_a_widget(client: TestClient) -> None:
    created = client.post(
        "/api/v1/widgets",
        json={"title": "Mine", "sql": "SELECT 1 AS n"},
    )
    widget_id = created.json()["id"]
    ada = _ada(client)
    _sign_in(client, "ada", ADA_PASSWORD)
    missing = client.get(f"/api/v1/widgets/{widget_id}")
    assert missing.status_code == 404
    listed = client.get("/api/v1/widgets")
    assert all(item["id"] != widget_id for item in listed.json())
    assert listed.json()[0]["widget_type"] == "now"
    assert ada["id"]


def test_query_hides_encrypted_sql_and_other_peoples_widgets(
    client: TestClient,
) -> None:
    client.post(
        "/api/v1/widgets",
        json={"title": "Owner widget", "sql": "SELECT 1 AS n"},
    )
    secret = client.post(
        "/api/v1/query",
        json={"sql": "SELECT sql_encrypted FROM user_widgets"},
    )
    assert secret.status_code == 409
    assert secret.json()["detail"]["code"] == "query.secret_column"
    titles = client.post(
        "/api/v1/query",
        json={"sql": "SELECT title FROM user_widgets"},
    )
    assert titles.status_code == 200, titles.text
    titles_seen = [row[0] for row in titles.json()["rows"]]
    assert "Owner widget" in titles_seen
    assert "Assigned to me" in titles_seen
    _ada(client)
    _sign_in(client, "ada", ADA_PASSWORD)
    client.put(
        "/api/v1/access/global/"
        + str(
            next(
                user["id"]
                for user in client.get("/api/v1/users").json()
                if user["username"] == "ada"
            )
        ),
        json={"direct_permissions": ["run_query"]},
    )
    # Access grant requires the owner. Sign back in as Tester.
    _sign_in(client, "Tester", "tester-password")
    ada_id = next(
        user["id"]
        for user in client.get("/api/v1/users").json()
        if user["username"] == "ada"
    )
    granted = client.put(
        f"/api/v1/access/global/{ada_id}",
        json={"direct_permissions": ["run_query"]},
    )
    assert granted.status_code == 200, granted.text
    _sign_in(client, "ada", ADA_PASSWORD)
    seen = client.post(
        "/api/v1/query",
        json={"sql": "SELECT title FROM user_widgets"},
    )
    assert seen.status_code == 200, seen.text
    ada_titles = [row[0] for row in seen.json()["rows"]]
    assert "Owner widget" not in ada_titles
    assert "Assigned to me" in ada_titles
