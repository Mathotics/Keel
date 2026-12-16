from fastapi.testclient import TestClient


def test_notes_round_trip_through_the_api(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "NOTE", "name": "Notes"},
    ).json()

    empty = client.get(f"/api/v1/projects/{project['id']}/notes")
    assert empty.status_code == 200
    assert empty.json() == {"project_id": project["id"], "sections": []}

    section = client.post(
        f"/api/v1/projects/{project['id']}/notes/sections",
        json={"title": "Design"},
    )
    assert section.status_code == 201
    section_id = section.json()["id"]

    page = client.post(
        f"/api/v1/notes/sections/{section_id}/pages",
        json={"title": "Colors", "body": "Use **blue**."},
    )
    assert page.status_code == 201
    page_id = page.json()["id"]

    saved = client.patch(
        f"/api/v1/notes/pages/{page_id}",
        json={"body": "Use **green**."},
    )
    assert saved.status_code == 200
    assert saved.json()["title"] == "Colors"
    assert saved.json()["body"] == "Use **green**."

    tree = client.get(f"/api/v1/projects/{project['id']}/notes").json()
    assert tree["sections"][0]["title"] == "Design"
    assert tree["sections"][0]["pages"][0]["body"] == "Use **green**."

    found = client.get("/api/v1/search", params={"q": "green"}).json()
    assert found["notes"][0]["id"] == page_id
    assert found["notes"][0]["title"] == "Colors"

    removed = client.delete(f"/api/v1/notes/pages/{page_id}")
    assert removed.status_code == 204
    gone = client.delete(f"/api/v1/notes/sections/{section_id}")
    assert gone.status_code == 204
    assert (
        client.get(f"/api/v1/projects/{project['id']}/notes").json()["sections"] == []
    )


def test_a_blank_note_title_is_rejected(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "NOTE", "name": "Notes"},
    ).json()
    refused = client.post(
        f"/api/v1/projects/{project['id']}/notes/sections",
        json={"title": "   "},
    )
    assert refused.status_code == 422
