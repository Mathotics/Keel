from typing import Any

from fastapi.testclient import TestClient

Json = dict[str, Any]


def _tester(client: TestClient) -> Json:
    return next(
        user
        for user in client.get("/api/v1/users").json()
        if user["display_name"] == "Tester"
    )


def test_the_outline_nests_a_child_and_the_chart_is_the_same_tree(
    client: TestClient,
) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    tester = _tester(client)
    epic = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Hull", "assignee_id": tester["id"]},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={
            "type": "story",
            "title": "Frame",
            "assignee_id": tester["id"],
            "parent_id": epic["id"],
        },
    )
    page = client.get("/wbs")
    assert page.status_code == 200
    assert "<h1>WBS</h1>" in page.text
    assert "Nothing assigned to you matches this breakdown." not in page.text
    assert 'class="keel-wbs keel-wbs--outline"' in page.text
    assert "1.1.1" in page.text
    assert page.text.index("Hull") < page.text.index("Frame")
    assert 'href="/issues/KEEL-2"' in page.text
    assert 'value="type"' in page.text and "checked" in page.text
    assert 'name="show" value="priority"' in page.text
    assert "data-keel-wbs-tools" in page.text
    assert "hidden" in page.text
    assert 'aria-label="Breakdown"' in page.text
    assert ">Parent<" in page.text
    assert ">Series<" in page.text
    assert ">Sprint<" in page.text
    assert ">Label<" in page.text
    assert ">Assignee<" in page.text
    assert 'href="/wbs?by=sprint"' in page.text
    grouped = client.get("/wbs?by=sprint")
    assert "Unscheduled" in grouped.text
    assert "1.1.1.1" not in grouped.text
    chart = client.get("/wbs?layout=chart")
    assert 'class="keel-wbs keel-wbs--chart"' in chart.text
    assert "Zoom in" in chart.text
    assert 'href="/wbs"' in chart.text
    effort = client.get("/wbs?fields=1&show=effort")
    assert "Estimate" in effort.text
    assert 'href="/wbs?layout=chart&amp;fields=1&amp;show=effort"' in effort.text


def test_a_project_page_lists_every_issue_and_the_bar_follows_the_project(
    client: TestClient,
) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    client.post("/api/v1/projects", json={"key": "SITE", "name": "Site"})
    tester = _tester(client)
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Mine", "assignee_id": tester["id"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Nobody"},
    )
    page = client.get("/projects/KEEL/wbs")
    assert page.status_code == 200
    assert "Mine" in page.text
    assert "Nobody" in page.text
    assert "SITE" not in page.text.split("<h1>", 1)[1]
    assert 'action="/projects/KEEL/wbs"' in page.text
    home = client.get("/").text
    nav = home.split('<nav class="keel-topbar__nav"', 1)[1].split("</nav>", 1)[0]
    assert nav.index('href="/gantt"') < nav.index('href="/wbs"')
    assert ">WBS<" in nav
    project_nav = page.text.split('<nav class="keel-topbar__nav"', 1)[1].split(
        "</nav>",
        1,
    )[0]
    assert 'href="/projects/KEEL/wbs"' in project_nav
    assert 'href="/wbs"' not in project_nav


def test_the_status_filter_stays_on_the_chart_link(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    tester = _tester(client)
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Open", "assignee_id": tester["id"]},
    )
    page = client.get("/wbs?status=todo")
    assert "Open" in page.text
    assert 'href="/wbs?layout=chart&amp;status=todo"' in page.text
