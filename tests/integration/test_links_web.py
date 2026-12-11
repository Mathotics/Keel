"""The dependency chart is a page, and a project page shows every issue."""

from typing import Any

from fastapi.testclient import TestClient

Json = dict[str, Any]


def _tester(client: TestClient) -> Json:
    return next(
        user
        for user in client.get("/api/v1/users").json()
        if user["display_name"] == "Tester"
    )


def test_assigned_issues_show_a_parent_line_and_a_blocks_arrow(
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
    later = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Paint", "assignee_id": tester["id"]},
    ).json()
    child = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={
            "type": "story",
            "title": "Frame",
            "assignee_id": tester["id"],
            "parent_id": epic["id"],
        },
    ).json()
    linked = client.post(
        "/api/v1/dependencies",
        json={
            "source_id": later["id"],
            "target_id": child["id"],
            "kind": "blocks",
        },
    )
    assert linked.status_code == 201

    page = client.get("/links")
    assert page.status_code == 200
    assert "<h1>Dependencies</h1>" in page.text
    assert 'href="/links"' in page.text
    assert page.text.index("KEEL-1 contains KEEL-3") < page.text.index(
        "KEEL-2 blocks KEEL-3",
    )
    assert 'data-kind="blocks"' in page.text
    assert 'marker-end="url(#keel-links-arrow)"' in page.text
    assert 'href="/issues/KEEL-3"' in page.text
    assert "Nothing assigned to you is on this chart." not in page.text


def test_a_project_page_includes_an_unassigned_issue_and_hides_another_project(
    client: TestClient,
) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    other = client.post(
        "/api/v1/projects",
        json={"key": "SITE", "name": "Site"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Loose"},
    )
    client.post(
        f"/api/v1/projects/{other['id']}/issues",
        json={"type": "story", "title": "Elsewhere"},
    )

    page = client.get("/projects/KEEL/links")
    assert page.status_code == 200
    assert "Loose" in page.text
    assert "Elsewhere" not in page.text
    assert "Nothing in this project is on this chart." not in page.text
    mine = client.get("/links")
    assert "Loose" not in mine.text
