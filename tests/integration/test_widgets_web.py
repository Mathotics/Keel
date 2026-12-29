from fastapi.testclient import TestClient


def test_home_shows_add_widget_and_empty_state(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "Add Widget" in page.text
    assert "No widgets yet." in page.text
    assert "Nothing assigned to you right now." in page.text


def test_home_can_add_refresh_and_delete_a_sql_widget(client: TestClient) -> None:
    client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"})
    form = client.get("/?widget=new")
    assert form.status_code == 200
    assert "Test Query" in form.text
    created = client.post(
        "/web/widgets",
        data={
            "title": "Project keys",
            "sql": "SELECT key FROM projects",
            "widget_type": "sql_table",
            "row_limit": "10",
            "refresh_seconds": "0",
            "width": "1",
            "height": "1",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303, created.text
    home = client.get("/")
    assert "Project keys" in home.text
    assert "KEEL" in home.text
    widget_id = client.get("/api/v1/widgets").json()[0]["id"]
    preview = client.post(
        "/web/widgets/preview",
        data={
            "title": "Project keys",
            "sql": "SELECT key FROM projects",
            "row_limit": "10",
            "refresh_seconds": "0",
            "widget_id": str(widget_id),
        },
    )
    assert preview.status_code == 200
    assert "KEEL" in preview.text
    edited = client.post(
        f"/web/widgets/{widget_id}",
        data={
            "title": "Keys",
            "sql": "SELECT key FROM projects",
            "row_limit": "5",
            "refresh_seconds": "0",
            "width": "2",
            "height": "1",
        },
        follow_redirects=False,
    )
    assert edited.status_code == 303
    moved = client.post(
        f"/web/widgets/{widget_id}/move",
        data={"direction": "up"},
        follow_redirects=False,
    )
    assert moved.status_code == 303
    resized = client.post(
        f"/web/widgets/{widget_id}/resize",
        data={"width": "1"},
        follow_redirects=False,
    )
    assert resized.status_code == 303
    home = client.get("/")
    assert "Keys" in home.text
    deleted = client.post(f"/web/widgets/{widget_id}/delete", follow_redirects=False)
    assert deleted.status_code == 303
    after = client.get("/")
    assert "Keys" not in after.text
    assert "No widgets yet." in after.text


def test_unsafe_widget_sql_shows_the_query_refusal(client: TestClient) -> None:
    created = client.post(
        "/web/widgets",
        data={
            "title": "Nope",
            "sql": "DELETE FROM issues",
            "widget_type": "sql_table",
            "refresh_seconds": "0",
            "width": "1",
            "height": "1",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert "Nope" in created.text
    assert "The query is not a single read-only command." in created.text
