from fastapi.testclient import TestClient


def _sql_widget(client: TestClient) -> dict[str, object]:
    widgets = client.get("/api/v1/widgets").json()
    return next(item for item in widgets if item["widget_type"] == "sql_table")


def test_home_shows_add_widget_and_default_inbox_widgets(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "Add Widget" in page.text
    assert "Assigned to me" in page.text
    assert "No widgets yet." not in page.text
    assert "Create a project" in page.text
    assert "keel-widget__move" in page.text
    assert 'name="direction" value="up"' in page.text
    assert 'name="direction" value="down"' in page.text
    assert ">Narrow<" in page.text or ">Widen<" in page.text
    assert 'src="/assets/js/widgets.js"' in page.text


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
    assert "<h2>Project keys</h2>" in home.text
    assert "keel-table__sort" in home.text
    widget_id = _sql_widget(client)["id"]
    client.cookies.set("keel_inbox", f"w{widget_id}")
    folded = client.get("/")
    marker = f'data-keel-inbox-panel="w{widget_id}"'
    start = folded.text.rindex("<details", 0, folded.text.index(marker))
    opening = folded.text[start : folded.text.index(">", start)]
    assert marker in opening
    assert " open" not in opening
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
    assert "Assigned to me" in after.text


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


def test_a_deleted_inbox_widget_can_be_added_back(client: TestClient) -> None:
    widgets = client.get("/api/v1/widgets").json()
    assigned = next(item for item in widgets if item["widget_type"] == "assigned")
    deleted = client.post(
        f"/web/widgets/{assigned['id']}/delete",
        follow_redirects=False,
    )
    assert deleted.status_code == 303
    missing = client.get("/")
    assert "<h2>Assigned to me</h2>" not in missing.text
    form = client.get("/?widget=new")
    assert ">Assigned to me</option>" in form.text
    restored = client.post(
        "/web/widgets",
        data={
            "title": "Assigned to me",
            "widget_type": "assigned",
            "width": "2",
            "height": "1",
        },
        follow_redirects=False,
    )
    assert restored.status_code == 303
    home = client.get("/")
    assert "<h2>Assigned to me</h2>" in home.text


def test_home_can_add_a_sql_chart_widget(client: TestClient) -> None:
    client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"})
    form = client.get("/?widget=new")
    assert "Pie Chart" in form.text
    assert "Bar Chart" in form.text
    assert "Line Chart" in form.text
    created = client.post(
        "/web/widgets",
        data={
            "title": "Project share",
            "sql": "SELECT key, 1 AS n FROM projects",
            "widget_type": "sql_pie",
            "row_limit": "10",
            "refresh_seconds": "0",
            "width": "2",
            "height": "2",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303, created.text
    home = client.get("/")
    assert "<h2>Project share</h2>" in home.text
    assert 'data-keel-chart="sql_pie"' in home.text
    assert 'class="keel-chart"' in home.text
    assert "KEEL" in home.text
