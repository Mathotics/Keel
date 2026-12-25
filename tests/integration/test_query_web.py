from fastapi.testclient import TestClient

from tests.integration.test_query_api import ADA_PASSWORD, _ada, _grant_query, _sign_in


def test_owner_opens_the_query_page(client: TestClient) -> None:
    page = client.get("/query")
    assert page.status_code == 200
    assert "Run Query" in page.text
    nav = page.text.split('<nav class="keel-topbar__nav"', 1)[1].split("</nav>", 1)[0]
    assert 'href="/query"' in nav
    assert ">Query<" in nav
    assert "password_hash" not in page.text
    assert "api_tokens" not in page.text
    assert "Samples" not in page.text
    assert "data-keel-samples" not in page.text
    assert 'data-keel-table="issues"' in page.text
    assert 'role="tablist"' in page.text
    assert 'class="keel-query__tab"' in page.text
    assert 'class="keel-button" type="button" data-keel-csv' in page.text
    assert "keel-query__exports-label" not in page.text


def test_member_without_the_permission_cannot_open_the_page(
    client: TestClient,
) -> None:
    _ada(client)
    _sign_in(client, "ada", ADA_PASSWORD)

    page = client.get("/query")
    assert page.status_code == 403
    assert "Run Query" not in page.text
    home_nav = (
        client.get("/")
        .text.split('<nav class="keel-topbar__nav"', 1)[1]
        .split(
            "</nav>",
            1,
        )[0]
    )
    assert 'href="/query"' not in home_nav
    assert ">Query<" not in home_nav


def test_admin_without_run_query_does_not_see_the_query_button(
    client: TestClient,
) -> None:
    ada = _ada(client)
    made_admin = client.put(
        f"/api/v1/access/global/{ada['id']}",
        json={"admin": True, "owner": False, "direct_permissions": []},
    )
    assert made_admin.status_code == 200, made_admin.text
    _sign_in(client, "ada", ADA_PASSWORD)

    home_nav = (
        client.get("/")
        .text.split('<nav class="keel-topbar__nav"', 1)[1]
        .split(
            "</nav>",
            1,
        )[0]
    )
    assert 'href="/query"' not in home_nav
    assert client.get("/query").status_code == 403


def test_granted_member_sees_the_query_button(client: TestClient) -> None:
    ada = _ada(client)
    _grant_query(client, ada["id"])
    _sign_in(client, "ada", ADA_PASSWORD)

    home_nav = (
        client.get("/")
        .text.split('<nav class="keel-topbar__nav"', 1)[1]
        .split(
            "</nav>",
            1,
        )[0]
    )
    assert 'href="/query"' in home_nav
    assert ">Query<" in home_nav


def test_schema_hides_secret_columns_and_sensitive_tables(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/query/schema")
    assert response.status_code == 200, response.text
    tables = {table["name"]: table for table in response.json()["tables"]}
    assert "issues" in tables
    assert "users" in tables
    assert "api_tokens" not in tables
    assert "auth_sessions" not in tables
    user_columns = {column["name"] for column in tables["users"]["columns"]}
    assert "username" in user_columns
    assert "password_hash" not in user_columns


def test_granted_member_schema_hides_admin_tables(client: TestClient) -> None:
    ada = _ada(client)
    _grant_query(client, ada["id"])
    _sign_in(client, "ada", ADA_PASSWORD)

    response = client.get("/api/v1/query/schema")
    assert response.status_code == 200, response.text
    names = {table["name"] for table in response.json()["tables"]}
    assert "projects" in names
    assert "users" not in names
    assert "request_logs" not in names


def test_fallback_form_runs_a_read_and_refuses_a_secret(
    client: TestClient,
) -> None:
    listed = client.post(
        "/web/query",
        data={"sql": "SELECT key, name FROM projects ORDER BY key"},
    )
    assert listed.status_code == 200
    assert "Rows returned" in listed.text

    refused = client.post(
        "/web/query",
        data={"sql": "SELECT password_hash FROM users"},
    )
    assert refused.status_code == 200
    assert "The query asks for a secret column." in refused.text
    sidebar = refused.text.split('aria-label="Schema"', 1)[1].split(
        "keel-query__work",
        1,
    )[0]
    assert "password_hash" not in sidebar
