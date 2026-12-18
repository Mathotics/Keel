from fastapi.testclient import TestClient


def _section_open(section_id: int) -> str:
    marker = f'data-keel-notes-section="{section_id}"'
    return f'<details class="keel-notes__section" open {marker}>'


def _section_closed(section_id: int) -> str:
    marker = f'data-keel-notes-section="{section_id}"'
    return f'<details class="keel-notes__section" {marker}>'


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
    assert "Page &amp; Section Manager" in page.text
    assert "Pages per page" not in page.text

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


def test_a_note_section_can_be_hidden(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "NOTE", "name": "Notes"},
    ).json()
    client.post(
        f"/web/projects/{project['id']}/notes/sections",
        data={"title": "Design"},
        follow_redirects=False,
    )
    section_id = client.get(f"/api/v1/projects/{project['id']}/notes").json()[
        "sections"
    ][0]["id"]
    created = client.post(
        f"/web/notes/sections/{section_id}/pages",
        data={"title": "Colors"},
        follow_redirects=False,
    )
    page_id = client.get(f"/api/v1/projects/{project['id']}/notes").json()["sections"][
        0
    ]["pages"][0]["id"]
    here = f"/projects/NOTE/notes?page={page_id}"
    assert created.headers["location"].startswith(here)

    page = client.get(here)
    assert page.status_code == 200
    assert "/assets/js/notes.js" in page.text
    assert _section_open(section_id) in page.text
    assert ">Hide</button>" in page.text

    hidden = client.post(
        "/web/notes/sections/folded",
        data={"collapsed": f"{section_id}.nope", "next": here},
        follow_redirects=False,
    )
    assert hidden.status_code == 303
    assert hidden.headers["location"] == here
    assert hidden.cookies["keel_notes_folded"] == str(section_id)
    again = client.get(here)
    assert _section_closed(section_id) in again.text
    assert ">Show</button>" in again.text
    assert "Colors" in again.text

    kept = client.post(
        "/web/notes/sections/folded",
        data={"collapsed": "", "present": "999", "next": here},
        follow_redirects=False,
    )
    assert kept.cookies["keel_notes_folded"] == str(section_id)

    shown = client.post(
        "/web/notes/sections/folded",
        data={"collapsed": "", "next": here},
        follow_redirects=False,
    )
    assert shown.status_code == 303
    opened = client.get(here)
    assert _section_open(section_id) in opened.text

    refused = client.post(
        "/web/notes/sections/folded",
        data={"collapsed": str(section_id), "next": "https://evil.example"},
        follow_redirects=False,
    )
    assert refused.headers["location"] == "/"
    assert client.cookies["keel_notes_folded"] == str(section_id)


def test_sections_and_their_pages_use_the_table_pager(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "NOTE", "name": "Notes"},
    ).json()
    first_section = client.post(
        f"/api/v1/projects/{project['id']}/notes/sections",
        json={"title": "Design"},
    ).json()
    second_section = client.post(
        f"/api/v1/projects/{project['id']}/notes/sections",
        json={"title": "Build"},
    ).json()
    alpha = client.post(
        f"/api/v1/notes/sections/{first_section['id']}/pages",
        json={"title": "Alpha"},
    ).json()
    beta = client.post(
        f"/api/v1/notes/sections/{first_section['id']}/pages",
        json={"title": "Beta"},
    ).json()
    gamma = client.post(
        f"/api/v1/notes/sections/{second_section['id']}/pages",
        json={"title": "Gamma"},
    ).json()

    first = client.get("/projects/NOTE/notes?sections_size=1")
    assert first.status_code == 200
    assert "Sections per page" in first.text
    assert "Pages per page" not in first.text
    assert ">First</" in first.text
    assert ">Previous</" in first.text
    assert ">Next</" in first.text
    assert ">Last</" in first.text
    assert "Alpha" in first.text
    assert "Gamma" not in first.text
    assert "sections_page=2" in first.text
    assert f"page={alpha['id']}" in first.text

    second = client.get(
        f"/projects/NOTE/notes?sections_size=1&sections_page=2&page={gamma['id']}"
    )
    assert "Gamma" in second.text
    assert "Alpha" not in second.text
    assert "Beta" not in second.text

    section_key = f"s{first_section['id']}"
    paged = client.get(f"/projects/NOTE/notes?{section_key}_size=1&page={alpha['id']}")
    assert "Pages per page" in paged.text
    assert "Alpha" in paged.text
    assert "Beta" not in paged.text
    assert f"{section_key}_page=2" in paged.text
    assert f"page={alpha['id']}" in paged.text

    later = client.get(
        f"/projects/NOTE/notes?{section_key}_size=1"
        f"&{section_key}_page=2&page={beta['id']}"
    )
    assert "Beta" in later.text
    assert "Alpha" not in later.text
