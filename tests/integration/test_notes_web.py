from fastapi.testclient import TestClient


def test_the_project_page_links_to_notes(client: TestClient) -> None:
    client.post("/api/v1/projects", json={"key": "NOTE", "name": "Notes"})
    page = client.get("/projects/NOTE")
    assert page.status_code == 200
    assert 'href="/projects/NOTE/notes"' in page.text
    assert ">Notes</a>" in page.text


def test_notes_can_be_written_from_the_page(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "NOTE", "name": "Notes"},
    ).json()

    empty = client.get("/projects/NOTE/notes")
    assert empty.status_code == 200
    assert "No notes yet." in empty.text
    assert 'name="body"' in empty.text or "Add section" in empty.text

    section = client.post(
        f"/web/projects/{project['id']}/notes/sections",
        data={"title": "Design"},
        follow_redirects=False,
    )
    assert section.status_code == 303
    section_id = client.get(f"/api/v1/projects/{project['id']}/notes").json()[
        "sections"
    ][0]["id"]

    created = client.post(
        f"/web/notes/sections/{section_id}/pages",
        data={"title": "Colors"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    page_id = client.get(f"/api/v1/projects/{project['id']}/notes").json()["sections"][
        0
    ]["pages"][0]["id"]
    assert created.headers["location"].startswith(
        f"/projects/NOTE/notes?page={page_id}"
    )

    saved = client.post(
        f"/web/notes/pages/{page_id}",
        data={"title": "Colors", "body": "Use **blue**."},
        follow_redirects=False,
    )
    assert saved.status_code == 303

    page = client.get(f"/projects/NOTE/notes?page={page_id}")
    assert page.status_code == 200
    assert "Colors" in page.text
    assert 'name="body"' in page.text
    assert "Use **blue**." in page.text
    assert "Write or preview" in page.text
    assert "No comments yet." in page.text

    commented = client.post(
        f"/web/notes/pages/{page_id}/comments",
        data={"body": "Mention the glass."},
        follow_redirects=True,
    )
    assert commented.status_code == 200
    assert "Mention the glass." in commented.text
    assert "Use **blue**." in commented.text
    assert "No comments yet." not in commented.text

    found = client.get("/search", params={"q": "blue"})
    assert found.status_code == 200
    assert f"/projects/NOTE/notes?page={page_id}" in found.text
