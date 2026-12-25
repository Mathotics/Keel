from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.integration.test_issues_api import create_issue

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


def _grant_query(client: TestClient, user_id: object) -> None:
    granted = client.put(
        f"/api/v1/access/global/{user_id}",
        json={"direct_permissions": ["run_query"]},
    )
    assert granted.status_code == 200, granted.text


def test_owner_can_count_issues_across_projects(client: TestClient) -> None:
    project = client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"})
    project_id = int(project.json()["id"])
    create_issue(client, project_id, title="Find the leak")
    create_issue(client, project_id, title="Paint the hall")

    response = client.post(
        "/api/v1/query",
        json={"sql": "SELECT COUNT(*) AS n FROM issues WHERE title LIKE '%leak%'"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["columns"] == ["n"]
    assert body["rows"] == [[1]]
    assert body["omitted"] is False
    assert body["truncated"] is False


def test_member_without_the_permission_is_forbidden(client: TestClient) -> None:
    _ada(client)
    _sign_in(client, "ada", ADA_PASSWORD)

    response = client.post("/api/v1/query", json={"sql": "SELECT 1"})

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "access.denied"
    assert "SELECT" not in response.text


def test_granted_member_sees_only_visible_issue_rows(client: TestClient) -> None:
    hidden = client.post("/api/v1/projects", json={"key": "HIDE", "name": "Hidden"})
    hidden_id = int(hidden.json()["id"])
    create_issue(client, hidden_id, title="Secret work")
    visible = client.post("/api/v1/projects", json={"key": "SHOW", "name": "Shown"})
    visible_id = int(visible.json()["id"])
    create_issue(client, visible_id, title="Open work")
    ada = _ada(client)
    role = client.post(
        f"/web/projects/{visible_id}/access/{ada['id']}",
        data={"role": "viewer"},
        follow_redirects=False,
    )
    assert role.status_code == 303, role.text
    _grant_query(client, ada["id"])
    _sign_in(client, "ada", ADA_PASSWORD)

    response = client.post(
        "/api/v1/query",
        json={"sql": "SELECT title FROM issues ORDER BY title"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["rows"] == [["Open work"]]
    assert body["omitted"] is True
    assert "Secret work" not in response.text
    assert "HIDE" not in response.text


def test_hidden_rows_cannot_be_probed_through_omitted_or_errors(
    client: TestClient,
) -> None:
    hidden = client.post("/api/v1/projects", json={"key": "HIDE", "name": "Hidden"})
    create_issue(client, int(hidden.json()["id"]), title="Secret work")
    visible = client.post("/api/v1/projects", json={"key": "SHOW", "name": "Shown"})
    visible_id = int(visible.json()["id"])
    create_issue(client, visible_id, title="Open work")
    ada = _ada(client)
    role = client.post(
        f"/web/projects/{visible_id}/access/{ada['id']}",
        data={"role": "viewer"},
        follow_redirects=False,
    )
    assert role.status_code == 303, role.text
    _grant_query(client, ada["id"])
    _sign_in(client, "ada", ADA_PASSWORD)

    probe = "SELECT 1 WHERE EXISTS (SELECT 1 FROM issues WHERE title = '{}')"
    present = client.post("/api/v1/query", json={"sql": probe.format("Secret work")})
    absent = client.post("/api/v1/query", json={"sql": probe.format("No such work")})
    assert present.status_code == 200, present.text
    assert absent.status_code == 200, absent.text
    assert present.json() == absent.json()

    admin_probe = "SELECT 1 WHERE (SELECT COUNT(*) FROM users) > {}"
    low = client.post("/api/v1/query", json={"sql": admin_probe.format(0)})
    high = client.post("/api/v1/query", json={"sql": admin_probe.format(1000)})
    assert low.json() == high.json()

    error_probe = client.post(
        "/api/v1/query",
        json={
            "sql": (
                "SELECT json(CASE WHEN EXISTS (SELECT 1 FROM issues "
                "WHERE title = 'Secret work') THEN '{' ELSE '1' END) AS j"
            ),
        },
    )
    assert error_probe.status_code == 200, error_probe.text


def test_write_and_secret_queries_are_refused_without_echo(
    client: TestClient,
) -> None:
    deleted = client.post("/api/v1/query", json={"sql": "DELETE FROM issues"})
    assert deleted.status_code == 409
    assert deleted.json()["detail"]["code"] == "query.not_read_only"
    assert "DELETE" not in deleted.text

    multi = client.post(
        "/api/v1/query",
        json={"sql": "SELECT 1; SELECT 2"},
    )
    assert multi.status_code == 409
    assert multi.json()["detail"]["code"] == "query.multiple_statements"

    secret = client.post(
        "/api/v1/query",
        json={"sql": "SELECT password_hash FROM users"},
    )
    assert secret.status_code == 409
    assert secret.json()["detail"]["code"] == "query.secret_column"
    assert "password_hash" not in secret.text

    starred = client.post("/api/v1/query", json={"sql": "SELECT * FROM users"})
    assert starred.status_code == 409
    assert starred.json()["detail"]["code"] == "query.secret_column"


def test_query_is_logged_without_the_sql(client: TestClient) -> None:
    sql = "SELECT title FROM issues WHERE title = 'do-not-log-this'"
    response = client.post("/api/v1/query", json={"sql": sql})
    assert response.status_code == 200, response.text

    html = client.get("/admin/log").text
    assert "/api/v1/query" in html
    assert "do-not-log-this" not in html
    assert sql not in html


def test_row_maximum_truncates_visible_rows(
    client: TestClient,
    app: FastAPI,
) -> None:
    project = client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"})
    project_id = int(project.json()["id"])
    create_issue(client, project_id, title="One")
    create_issue(client, project_id, title="Two")
    app.state.settings.query_max_rows = 1

    response = client.post(
        "/api/v1/query",
        json={"sql": "SELECT title FROM issues ORDER BY id"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["rows"] == [["One"]]
    assert body["truncated"] is True


def test_granted_member_receives_no_user_rows(client: TestClient) -> None:
    ada = _ada(client)
    _grant_query(client, ada["id"])
    _sign_in(client, "ada", ADA_PASSWORD)

    response = client.post(
        "/api/v1/query",
        json={"sql": "SELECT username FROM users"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["rows"] == []
    assert body["omitted"] is True
    assert "Tester" not in response.text
    assert "ada" not in response.text


def test_table_list_hides_admin_tables_from_a_granted_member(
    client: TestClient,
) -> None:
    ada = _ada(client)
    _grant_query(client, ada["id"])
    _sign_in(client, "ada", ADA_PASSWORD)

    response = client.post(
        "/api/v1/query",
        json={"sql": "SELECT name FROM sqlite_master WHERE type = 'table'"},
    )

    assert response.status_code == 200, response.text
    names = {row[0] for row in response.json()["rows"]}
    assert "projects" in names
    assert "users" not in names
    assert response.json()["omitted"] is True


def test_invalid_sql_is_refused_without_echo(client: TestClient) -> None:
    response = client.post(
        "/api/v1/query",
        json={"sql": "SELECT missing_column FROM issues"},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "query.invalid"
    assert "missing_column" not in response.text


def test_time_maximum_fails_the_call(client: TestClient, app: FastAPI) -> None:
    app.state.settings.query_max_seconds = 1
    response = client.post(
        "/api/v1/query",
        json={
            "sql": (
                "WITH RECURSIVE cnt(x) AS ("
                "SELECT 1 UNION ALL SELECT x + 1 FROM cnt"
                ") SELECT count(*) FROM cnt"
            ),
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "query.timeout"


def test_admin_does_not_receive_the_query_permission(client: TestClient) -> None:
    ada = _ada(client)
    made_admin = client.put(
        f"/api/v1/access/global/{ada['id']}",
        json={"admin": True, "owner": False, "direct_permissions": []},
    )
    assert made_admin.status_code == 200, made_admin.text
    _sign_in(client, "ada", ADA_PASSWORD)

    refused = client.post("/api/v1/query", json={"sql": "SELECT 1"})
    assert refused.status_code == 403
