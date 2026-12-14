from typing import Any

import pytest
from fastapi.testclient import TestClient

Json = dict[str, Any]


@pytest.fixture
def project(client: TestClient) -> Json:
    created: Json = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    return created


def test_the_project_list_page_lists_projects(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects")

    assert page.status_code == 200
    assert "KEEL" in page.text
    assert "/projects/KEEL" in page.text
    assert "Projects per page" in page.text
    assert "1–1 of 1" in page.text


def test_the_project_list_pages_in_key_order(client: TestClient) -> None:
    for key in ("AA", "AB", "AC", "AD", "AE", "AF", "AG"):
        created = client.post(
            "/api/v1/projects",
            json={"key": key, "name": f"Project {key}"},
        )
        assert created.status_code == 201

    page = client.get("/projects?size=5")

    assert page.status_code == 200
    assert "1–5 of 7" in page.text
    assert "Project AA" in page.text
    assert "Project AE" in page.text
    assert "Project AF" not in page.text
    assert "Project AG" not in page.text
    assert 'href="/projects?page=2&amp;size=5"' in page.text
    assert 'aria-disabled="true">First' in page.text
    assert 'value="5" selected' in page.text
    for count in (1, 5, 10, 20, 50, 100):
        assert f'value="{count}"' in page.text

    later = client.get("/projects?size=5&page=2")
    assert "6–7 of 7" in later.text
    assert "Project AF" in later.text
    assert "Project AG" in later.text
    assert "Project AE" not in later.text
    assert 'aria-disabled="true">Next' in later.text

    clamped = client.get("/projects?size=5&page=9")
    assert "Project AG" in clamped.text
    assert "6–7 of 7" in clamped.text


def test_a_project_is_created_from_the_form(client: TestClient) -> None:
    response = client.post(
        "/web/projects",
        data={"key": "site", "name": "Site"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/projects/SITE"


def test_a_bad_key_returns_to_the_form_with_the_message(client: TestClient) -> None:
    response = client.post(
        "/web/projects",
        data={"key": "1", "name": "Site"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith("/projects?error=")


def test_the_project_page_shows_status_counts(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Something"},
    )

    page = client.get("/projects/KEEL")
    assert page.status_code == 200
    assert "To Do" in page.text
    assert "To Do</span> 1" in page.text
    assert "README" in page.text
    assert "KEEL-1" not in page.text
    assert "Issues per page" not in page.text


def test_the_project_page_shows_the_readme_instead_of_the_issue_table(
    client: TestClient,
    project: Json,
) -> None:
    client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"readme": "# Welcome\n\nRead **this** first."},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Hidden from the homepage"},
    )

    page = client.get("/projects/KEEL")
    assert page.status_code == 200
    assert "<h2>README</h2>" in page.text
    assert "<h1>Welcome</h1>" in page.text
    assert "<strong>this</strong>" in page.text
    assert "Hidden from the homepage" not in page.text
    assert 'href="/projects/KEEL/board"' in page.text


def test_the_project_readme_saves_from_the_homepage_form(
    client: TestClient,
    project: Json,
) -> None:
    saved = client.post(
        f"/web/projects/{project['id']}/readme",
        data={"readme": "Ship notes"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert saved.headers["location"] == "/projects/KEEL"
    page = client.get("/projects/KEEL")
    assert "Ship notes" in page.text
    assert (
        client.get(f"/api/v1/projects/{project['id']}").json()["readme"] == "Ship notes"
    )


def test_an_unknown_project_page_is_not_found(client: TestClient) -> None:
    response = client.get("/projects/NOPE")

    assert response.status_code == 404
    assert "<h1>Not found</h1>" in response.text
    assert "No project with key NOPE." in response.text


def test_a_project_is_renamed_from_the_form(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/web/projects/{project['id']}/update",
        data={"name": "Keel Tracker", "description": "A tracker", "currency": "USD"},
    )

    page = client.get("/projects/KEEL")
    assert "Keel Tracker" in page.text


def test_a_blank_name_on_update_returns_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    response = client.post(
        f"/web/projects/{project['id']}/update",
        data={"name": "  ", "description": "", "currency": "USD"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/projects/KEEL?error=")
    assert "needs a name" in client.get(location).text


def test_a_project_is_deleted_from_the_form(
    client: TestClient,
    project: Json,
) -> None:
    response = client.post(
        f"/web/projects/{project['id']}/delete",
        follow_redirects=False,
    )

    assert response.headers["location"] == "/projects"
    assert client.get("/projects/KEEL").status_code == 404


def test_the_project_form_saves_sprint_cadence(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects/KEEL")
    assert 'name="sprint_cadence"' in page.text
    assert 'name="sprint_cadence_days"' in page.text
    assert 'name="sprint_ahead"' in page.text

    saved = client.post(
        f"/web/projects/{project['id']}/update",
        data={
            "name": "Keel",
            "description": "",
            "sprint_cadence": "weekly",
            "sprint_cadence_days": "",
            "sprint_ahead": "2",
            "currency": "USD",
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    location = saved.headers["location"]
    assert "notice=" in location
    follow = client.get(location)
    assert "Opened" in follow.text
    assert "automatically" in follow.text
    body = client.get("/api/v1/projects/" + str(project["id"])).json()
    assert body["sprint_cadence"] == "weekly"
    assert body["sprint_ahead"] == 2
    sprints = client.get(f"/api/v1/projects/{project['id']}/sprints").json()
    assert len(sprints) == 3


def test_an_unknown_cadence_returns_to_the_project_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    response = client.post(
        f"/web/projects/{project['id']}/update",
        data={
            "name": "Keel",
            "description": "",
            "sprint_cadence": "whenever",
            "sprint_cadence_days": "abc",
            "sprint_ahead": "0",
            "currency": "USD",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/projects/KEEL?error=")
    assert "not a sprint cadence" in client.get(location).text


def test_a_non_numeric_day_count_returns_to_the_project_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    response = client.post(
        f"/web/projects/{project['id']}/update",
        data={
            "name": "Keel",
            "description": "",
            "sprint_cadence": "weekly",
            "sprint_cadence_days": "abc",
            "sprint_ahead": "0",
            "currency": "USD",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/projects/KEEL?error=")
    assert "at least 1" in client.get(location).text


def test_a_non_numeric_ahead_count_returns_to_the_project_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    response = client.post(
        f"/web/projects/{project['id']}/update",
        data={
            "name": "Keel",
            "description": "",
            "sprint_cadence": "weekly",
            "sprint_cadence_days": "",
            "sprint_ahead": "abc",
            "currency": "USD",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/projects/KEEL?error=")
    assert "Sprints in advance" in client.get(location).text


def test_the_project_form_saves_a_currency_and_refuses_a_blank_one(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects/KEEL")
    assert '<select id="project-currency" name="currency" required>' in page.text
    assert '<option value="USD" selected>USD</option>' in page.text
    assert '<option value="EUR">EUR</option>' in page.text
    assert '<option value="JPY">JPY</option>' in page.text

    saved = client.post(
        f"/web/projects/{project['id']}/update",
        data={
            "name": "Keel",
            "description": "",
            "sprint_cadence": "off",
            "sprint_cadence_days": "",
            "sprint_ahead": "0",
            "currency": "jpy",
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert client.get(f"/api/v1/projects/{project['id']}").json()["currency"] == "JPY"
    create = client.get(f"/create?project={project['key']}")
    assert 'value="¥0.00 JPY"' in create.text

    refused = client.post(
        f"/web/projects/{project['id']}/update",
        data={
            "name": "Keel",
            "description": "",
            "sprint_cadence": "off",
            "sprint_cadence_days": "",
            "sprint_ahead": "0",
            "currency": "",
        },
        follow_redirects=False,
    )
    assert refused.headers["location"].startswith("/projects/KEEL?error=")
    assert client.get(f"/api/v1/projects/{project['id']}").json()["currency"] == "JPY"
