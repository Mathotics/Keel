import re
from typing import Any
from urllib.parse import parse_qs, urlparse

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


def _client_key(html: str) -> str:
    matched = re.search(r'name="client_key" value="([^"]+)"', html)
    assert matched is not None
    return matched.group(1)


def submit_issue(client: TestClient, project: Json, **fields: str) -> str:
    data = {"type": "story", "title": "Something", "status": "todo", **fields}
    response = client.post(
        f"/web/projects/{project['id']}/issues",
        data=data,
        follow_redirects=False,
    )
    return str(response.headers["location"])


def test_the_new_issue_form_renders(client: TestClient, project: Json) -> None:
    redirected = client.get(
        f"/projects/{project['key']}/issues/new",
        follow_redirects=False,
    )
    assert redirected.status_code == 303
    assert redirected.headers["location"] == f"/create?project={project['key']}"

    page = client.get(f"/create?project={project['key']}")
    assert page.status_code == 200
    assert 'name="title"' in page.text
    assert 'name="project"' in page.text
    assert 'name="client_key"' in page.text
    assert "data-keel-submit-once" in page.text
    assert "/assets/js/submit-once.js" in page.text
    assert 'data-keel-lookup="projects"' in page.text
    project_at = page.text.index('data-keel-lookup="projects"')
    project_list = page.text.index('id="issue-project-list"', project_at)
    assert "<ul" not in page.text[project_at:project_list]
    assert page.text.rfind("<p", 0, project_at) < page.text.rfind("<div", 0, project_at)
    assert 'value="KEEL — Keel"' in page.text
    assert 'name="project_id"' in page.text
    named = client.get("/create", params={"project": "Keel"})
    assert 'value="KEEL — Keel"' in named.text
    assert 'name="title"' in named.text
    missing = client.get("/create", params={"project": "nope"})
    assert missing.status_code == 200
    assert "Choose a project from the list." in missing.text
    assert 'name="title"' not in missing.text
    assert "Epic" in page.text
    assert 'name="description"' in page.text
    assert 'name="definition_of_done"' in page.text
    assert 'name="location"' in page.text
    assert 'name="target_release"' in page.text
    assert 'name="business_value"' in page.text
    assert 'name="status"' in page.text
    assert ">Cancelled<" in page.text
    assert 'name="priority"' in page.text
    assert 'name="impact"' in page.text
    assert 'name="risk_assessment"' in page.text
    assert "P1 — Highest" in page.text
    assert "P4 — Minor" in page.text
    assert 'value="p4" selected' in page.text
    assert 'name="assignee_query"' in page.text
    assert 'name="approver_query"' in page.text
    assert 'data-keel-lookup="users"' in page.text
    assert 'name="parent_query"' in page.text
    assert 'data-keel-lookup="issues"' in page.text
    assert 'name="sprint_id"' in page.text
    assert 'name="due_at"' in page.text
    assert 'name="start_at"' in page.text
    assert 'name="estimate"' in page.text
    assert 'name="remaining"' in page.text
    assert 'name="spent"' in page.text
    assert 'name="points"' in page.text
    planning = page.text.split("<legend>Planning</legend>", 1)[1].split(
        "</fieldset>", 1
    )[0]
    effort = page.text.split("<legend>Dates and effort</legend>", 1)[1].split(
        "</fieldset>", 1
    )[0]
    assert 'name="points"' in planning
    assert "Story points" not in effort
    assert 'name="estimate"' in effort
    assert 'class="keel-type-select"' in page.text
    assert 'data-type="story"' in page.text


def test_an_issue_is_created_and_lands_on_its_page(
    client: TestClient,
    project: Json,
) -> None:
    location = submit_issue(client, project, title="Rework onboarding")

    assert location == "/issues/KEEL-1"
    page = client.get(location)
    assert page.status_code == 200
    assert "Rework onboarding" in page.text


def test_posting_the_create_form_twice_files_one_issue(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get(f"/create?project={project['key']}")
    token = _client_key(page.text)
    data = {
        "project_id": str(project["id"]),
        "type": "story",
        "title": "Once",
        "client_key": token,
    }
    first = client.post("/web/issues", data=data, follow_redirects=False)
    second = client.post("/web/issues", data=data, follow_redirects=False)

    assert first.status_code == 303
    assert first.headers["location"] == "/issues/KEEL-1"
    assert second.headers["location"] == "/issues/KEEL-1"
    issues = client.get(f"/api/v1/projects/{project['id']}/issues").json()
    assert [item["title"] for item in issues] == ["Once"]

    fresh = _client_key(client.get(f"/create?project={project['key']}").text)
    assert fresh != token
    another = client.post(
        "/web/issues",
        data={**data, "title": "Twice", "client_key": fresh},
        follow_redirects=False,
    )
    assert another.headers["location"] == "/issues/KEEL-2"


def test_create_from_the_menu_needs_only_a_title(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get(f"/create?project={project['key']}")
    assert f'value="{project["key"]} — {project["name"]}"' in page.text
    assert f'name="project_id" value="{project["id"]}"' in page.text

    created = client.post(
        "/web/issues",
        data={"project_id": str(project["id"]), "type": "story", "title": "Quick"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    assert created.headers["location"] == "/issues/KEEL-1"
    detail = client.get("/issues/KEEL-1")
    assert "Quick" in detail.text
    assert "<dt>Reporter</dt>" in detail.text
    assert "<dd>Tester</dd>" in detail.text

    blank = client.post(
        "/web/issues",
        data={"project_id": str(project["id"]), "type": "story", "title": "  "},
        follow_redirects=False,
    )
    assert blank.headers["location"].startswith(
        f"/create?project={project['key']}&error=",
    )


def test_create_can_set_the_other_fields_at_birth(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        "/web/issues",
        data={"project_id": str(project["id"]), "type": "epic", "title": "Parent"},
        follow_redirects=False,
    )
    parent_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    tester = client.get("/api/v1/users").json()[0]["id"]
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "One"},
    ).json()

    created = client.post(
        "/web/issues",
        data={
            "project_id": str(project["id"]),
            "type": "story",
            "title": "Full",
            "description": "Body text",
            "definition_of_done": "Reviewed and deployed",
            "location": "The shed",
            "target_release": "2026.12",
            "status": "in_progress",
            "priority": "p1",
            "parent_id": str(parent_id),
            "assignee_id": str(tester),
            "approver_id": str(tester),
            "sprint_id": str(sprint["id"]),
            "due_at": "2026-11-02T08:15",
            "estimate": "2h",
            "remaining": "90m",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    assert created.headers["location"] == "/issues/KEEL-2"
    page = client.get("/issues/KEEL-2")
    html = page.text
    assert "Full" in html
    assert "Body text" in html
    assert "Reviewed and deployed" in html
    assert 'value="The shed"' in html
    assert 'value="2026.12"' in html
    assert "In Progress" in html
    assert "P1 — Highest" in html
    assert 'value="2026-11-02T08:15"' in html
    assert f'value="{tester}" selected' in html or f'value="{tester}"selected' in html
    assert 'value="KEEL-1 — Parent"' in html
    assert f'value="{sprint["id"]}" selected' in html or (
        f'value="{sprint["id"]}"selected' in html
    )
    assert 'value="2h"' in html
    assert 'value="1h 30m"' in html or 'value="90m"' in html
    listed = client.get(f"/api/v1/projects/{project['id']}/issues").json()
    full = next(row for row in listed if row["title"] == "Full")
    assert full["approver_id"] == tester


def test_create_without_a_project_asks_for_one(client: TestClient) -> None:
    page = client.get("/create")
    assert "Create a" in page.text
    assert 'href="/projects"' in page.text

    refused = client.post(
        "/web/issues",
        data={"type": "story", "title": "Nowhere"},
        follow_redirects=False,
    )
    assert refused.headers["location"].startswith("/create?error=")


def test_create_from_a_project_page_preselects_it(
    client: TestClient,
    project: Json,
) -> None:
    header = (
        client.get(f"/projects/{project['key']}")
        .text.split("<header", 1)[1]
        .split("</header>", 1)[0]
    )
    assert f'href="/create?project={project["key"]}"' in header


def test_the_issue_page_shows_its_children(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(client, project, title="Story", parent_id=str(epic_id))

    page = client.get("/issues/KEEL-1")
    assert "KEEL-2" in page.text
    assert "Story" in page.text


def test_a_child_can_be_created_from_an_epic_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    page = client.get("/issues/KEEL-1")
    assert ">Add Story<" in page.text
    assert "/web/issues/" in page.text and "/children" in page.text
    assert ">Add Subtask<" not in page.text

    created = client.post(
        f"/web/issues/{epic_id}/children",
        data={"title": "First story"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    assert created.headers["location"] == "/issues/KEEL-1"
    parent = client.get("/issues/KEEL-1")
    assert "KEEL-2" in parent.text
    assert "First story" in parent.text
    issues = client.get(f"/api/v1/projects/{project['id']}/issues").json()
    child = next(item for item in issues if item["title"] == "First story")
    assert child["type"] == "story"
    assert child["parent_id"] == epic_id


def test_adding_the_same_child_twice_files_one(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    token = _client_key(client.get("/issues/KEEL-1").text)
    data = {"title": "First story", "client_key": token}

    first = client.post(
        f"/web/issues/{epic_id}/children",
        data=data,
        follow_redirects=False,
    )
    second = client.post(
        f"/web/issues/{epic_id}/children",
        data=data,
        follow_redirects=False,
    )

    assert first.headers["location"] == "/issues/KEEL-1"
    assert second.headers["location"] == "/issues/KEEL-1"
    titles = [
        item["title"]
        for item in client.get(f"/api/v1/projects/{project['id']}/issues").json()
    ]
    assert titles.count("First story") == 1


def test_a_child_can_be_created_from_a_story_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(client, project, title="Story", parent_id=str(epic_id))
    story_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[1]["id"]

    page = client.get("/issues/KEEL-2")
    assert ">Add Subtask<" in page.text
    assert ">Add Story<" not in page.text

    created = client.post(
        f"/web/issues/{story_id}/children",
        data={"title": "A cut"},
        follow_redirects=False,
    )
    assert created.headers["location"] == "/issues/KEEL-2"
    issues = client.get(f"/api/v1/projects/{project['id']}/issues").json()
    child = next(item for item in issues if item["title"] == "A cut")
    assert child["type"] == "subtask"
    assert child["parent_id"] == story_id
    assert "A cut" in client.get("/issues/KEEL-2").text


def test_a_subtask_page_has_no_child_form(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(client, project, title="Story", parent_id=str(epic_id))
    story_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[1]["id"]
    submit_issue(
        client,
        project,
        type="subtask",
        title="Cut",
        parent_id=str(story_id),
    )
    subtask_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[2]["id"]

    page = client.get("/issues/KEEL-3")
    assert "/children" not in page.text
    assert ">Add Story<" not in page.text
    assert ">Add Subtask<" not in page.text

    refused = client.post(
        f"/web/issues/{subtask_id}/children",
        data={"title": "Too deep"},
        follow_redirects=False,
    )
    assert refused.status_code == 303
    message = parse_qs(urlparse(refused.headers["location"]).query)["error"][0]
    assert "cannot have children" in message
    remaining = client.get(f"/api/v1/projects/{project['id']}/issues").json()
    assert remaining[-1]["title"] == "Cut"
    assert all(item["title"] != "Too deep" for item in remaining)


def test_a_blank_child_title_returns_to_the_issue(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    response = client.post(
        f"/web/issues/{epic_id}/children",
        data={"title": "  "},
        follow_redirects=False,
    )
    assert response.status_code == 303
    message = parse_qs(urlparse(response.headers["location"]).query)["error"][0]
    assert "title" in message.lower()
    assert len(client.get(f"/api/v1/projects/{project['id']}/issues").json()) == 1


def test_an_illegal_parent_returns_to_the_form_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    location = submit_issue(
        client,
        project,
        type="subtask",
        title="Subtask",
        parent_id=str(epic_id),
    )

    assert location.startswith("/create?project=KEEL&error=")
    page = client.get(location)
    assert "never has a parent" in page.text or "may only sit under" in page.text


def test_an_issue_is_edited_on_its_page(client: TestClient, project: Json) -> None:
    submit_issue(client, project, title="Original")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    page = client.get("/issues/KEEL-1")
    assert "Original" in page.text
    assert ">Edit<" not in page.text
    assert 'name="title"' in page.text
    assert 'name="type"' in page.text
    assert 'name="priority"' in page.text
    assert 'name="impact"' in page.text
    assert 'name="risk_assessment"' in page.text
    assert 'class="keel-type-select"' in page.text
    assert 'data-type="story"' in page.text
    assert 'name="description"' in page.text
    assert 'name="parent_query"' in page.text
    assert 'data-keel-lookup="issues"' in page.text

    renamed = client.post(
        f"/web/issues/{issue_id}/title",
        data={"title": "Renamed"},
        follow_redirects=False,
    )
    assert renamed.headers["location"] == "/issues/KEEL-1"
    assert "Renamed" in client.get("/issues/KEEL-1").text

    moved = client.post(
        f"/web/issues/{issue_id}/status",
        data={"status": "in_progress", "next": "/issues/KEEL-1"},
        follow_redirects=False,
    )
    assert moved.headers["location"] == "/issues/KEEL-1"
    due = client.post(
        f"/web/issues/{issue_id}/due",
        data={"due_at": "2026-11-02T08:15"},
        follow_redirects=False,
    )
    assert due.headers["location"] == "/issues/KEEL-1"
    page = client.get("/issues/KEEL-1")
    assert "In Progress" in page.text
    assert "P4 — Minor" in page.text
    assert 'value="2026-11-02T08:15"' in page.text

    ranked = client.post(
        f"/web/issues/{issue_id}/priority",
        data={"priority": "p1"},
        follow_redirects=False,
    )
    assert ranked.headers["location"] == "/issues/KEEL-1"
    assert "P1 — Highest" in client.get("/issues/KEEL-1").text


def test_the_old_edit_url_redirects_to_the_issue(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    response = client.get("/issues/KEEL-1/edit", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/issues/KEEL-1"


def test_deleting_a_parent_returns_the_coded_message(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(client, project, title="Story", parent_id=str(epic_id))

    response = client.post(
        f"/web/issues/{epic_id}/delete",
        follow_redirects=False,
    )

    assert response.headers["location"].startswith("/issues/KEEL-1?error=")


def test_deleting_a_leaf_returns_to_the_project(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Story")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    response = client.post(
        f"/web/issues/{issue_id}/delete",
        follow_redirects=False,
    )

    assert response.headers["location"] == "/projects/KEEL"


def test_an_unknown_issue_page_is_not_found(
    client: TestClient,
    project: Json,
) -> None:
    response = client.get(f"/issues/{project['key']}-99")

    assert response.status_code == 404
    assert "text/html" in response.headers["content-type"]
    assert "<h1>Not found</h1>" in response.text
    assert f"No issue {project['key']}-99." in response.text
    assert '"detail"' not in response.text


def _panel_tag(html: str, key: str) -> str:
    marker = f'data-keel-issue-panel="{key}"'
    index = html.index(marker)
    start = html.rfind("<details", 0, index)
    return html[start : html.index(">", index)]


def test_issue_panels_fold_and_stay_folded(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    page = client.get("/issues/KEEL-1")
    html = page.text
    assert "/assets/js/issue-panels.js" in html
    assert html.count('class="keel-fold__count"') == 4
    for key in (
        "description",
        "definition_of_done",
        "children",
        "dependencies",
        "history",
        "comments",
    ):
        tag = _panel_tag(html, key)
        assert " open" in tag
        summary = html[html.index(tag) : html.index("</summary>", html.index(tag))]
        assert "Minimize" in summary

    folded = client.post(
        "/web/issue-panels",
        data={"collapsed": "comments.nope", "next": "/issues/KEEL-1"},
        follow_redirects=False,
    )
    assert folded.status_code == 303
    assert folded.headers["location"] == "/issues/KEEL-1"
    assert folded.cookies["keel_issue_panels"] == "comments"

    again = client.get("/issues/KEEL-1").text
    assert " open" not in _panel_tag(again, "comments")
    assert " open" in _panel_tag(again, "history")
    comments = again[
        again.index('data-keel-issue-panel="comments"') : again.index(
            "</summary>",
            again.index('data-keel-issue-panel="comments"'),
        )
    ]
    assert "Expand" in comments
    assert "No comments yet." in again

    refused = client.post(
        "/web/issue-panels",
        data={"collapsed": "history", "next": "https://evil.example"},
        follow_redirects=False,
    )
    assert refused.headers["location"] == "/"
    assert client.cookies["keel_issue_panels"] == "history"


def test_the_issue_page_shows_its_metadata(client: TestClient, project: Json) -> None:
    submit_issue(client, project, title="Ready", due_at="2026-09-15T17:00")

    page = client.get("/issues/KEEL-1")
    assert "Created on" in page.text
    assert "Updated on" in page.text
    assert "Due date" in page.text
    assert 'name="due_at"' in page.text
    assert 'type="datetime-local"' in page.text
    assert 'value="2026-09-15T17:00"' in page.text
    assert "Reporter" in page.text
    assert 'name="status"' in page.text
    assert 'value="todo" selected' in page.text or 'value="todo"selected' in page.text
    assert 'name="assignee_query"' in page.text
    assert 'name="approver_query"' in page.text
    assert ">Approver<" in page.text
    assert 'data-keel-lookup="users"' in page.text
    assert 'name="sprint_id"' in page.text
    assert 'name="estimate"' in page.text
    assert 'name="remaining"' in page.text
    assert 'name="spent"' in page.text
    assert 'name="points"' in page.text
    spent_at = page.text.index("<dt>Time spent</dt>")
    points_at = page.text.index("<dt>Story points</dt>")
    between = page.text[spent_at:points_at]
    assert between.count("<div") < between.count("</div>")
    assert "data-keel-autosubmit" in page.text
    assert "keel-autosubmit__fallback" in page.text


def test_assignee_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    person = client.get("/api/v1/users").json()[0]

    response = client.post(
        f"/web/issues/{issue_id}/assignee",
        data={"assignee_id": str(person["id"])},
        follow_redirects=False,
    )

    assert response.headers["location"] == "/issues/KEEL-1"
    page = client.get("/issues/KEEL-1")
    assert f'value="{person["display_name"]}"' in page.text
    assert 'data-keel-lookup="users"' in page.text
    assert 'name="assignee_id"' not in page.text
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["assignee_id"] == person["id"]

    by_name = client.post(
        f"/web/issues/{issue_id}/assignee",
        data={"assignee_query": person["display_name"]},
        follow_redirects=False,
    )
    assert by_name.headers["location"] == "/issues/KEEL-1"
    named = client.get(f"/api/v1/issues/{issue_id}").json()
    assert named["assignee_id"] == person["id"]

    cleared = client.post(
        f"/web/issues/{issue_id}/assignee",
        data={"assignee_id": ""},
        follow_redirects=False,
    )
    assert cleared.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["assignee_id"] is None


def test_approver_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    person = client.get("/api/v1/users").json()[0]

    response = client.post(
        f"/web/issues/{issue_id}/approver",
        data={"approver_id": str(person["id"])},
        follow_redirects=False,
    )

    assert response.headers["location"] == "/issues/KEEL-1"
    page = client.get("/issues/KEEL-1")
    assert f'value="{person["display_name"]}"' in page.text
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["approver_id"] == person["id"]
    assert stored["status"] == "todo"
    assert stored["assignee_id"] is None

    cleared = client.post(
        f"/web/issues/{issue_id}/approver",
        data={"approver_query": "None"},
        follow_redirects=False,
    )
    assert cleared.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["approver_id"] is None


def test_assign_to_me_sets_the_signed_in_user(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    me = next(
        user
        for user in client.get("/api/v1/users").json()
        if user["display_name"] == "Tester"
    )
    page = client.get("/issues/KEEL-1")
    start = page.text.index(f'action="/web/issues/{issue_id}/assignee"')
    form = page.text[start : page.text.index("</form>", start)]
    assert "Assign to me" in form
    assert 'name="assign_to_me"' in form
    assert f'data-keel-assign-me="{me["id"]}"' in form
    assert 'data-keel-assign-me-label="Tester"' in form

    response = client.post(
        f"/web/issues/{issue_id}/assignee",
        data={
            "assign_to_me": "1",
            "assignee_query": "not a person",
            "assignee_id": "99999",
        },
        follow_redirects=False,
    )
    assert response.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["assignee_id"] == me["id"]
    assert 'value="Tester"' in client.get("/issues/KEEL-1").text


def test_assign_to_active_sprint_sets_the_active_sprint(
    client: TestClient,
    project: Json,
) -> None:
    planned = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Later"},
    ).json()
    active = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    client.post(f"/api/v1/sprints/{active['id']}/start")
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    page = client.get("/issues/KEEL-1")
    start = page.text.index(f'action="/web/issues/{issue_id}/sprint"')
    form = page.text[start : page.text.index("</form>", start)]
    assert "Assign to active sprint" in form
    assert 'name="assign_to_active_sprint"' in form
    assert f'data-keel-assign-sprint="{active["id"]}"' in form
    assert f'data-keel-assign-sprint="{planned["id"]}"' not in form

    response = client.post(
        f"/web/issues/{issue_id}/sprint",
        data={
            "assign_to_active_sprint": "1",
            "sprint_id": str(planned["id"]),
        },
        follow_redirects=False,
    )
    assert response.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["sprint_id"] == active["id"]
    assert f'value="{active["id"]}" selected' in client.get("/issues/KEEL-1").text


def test_assign_to_active_sprint_is_absent_without_one(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Later"},
    )
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    page = client.get("/issues/KEEL-1")
    start = page.text.index(f'action="/web/issues/{issue_id}/sprint"')
    form = page.text[start : page.text.index("</form>", start)]
    assert "Assign to active sprint" not in form
    create = client.get(f"/create?project={project['key']}")
    assert "Assign to active sprint" not in create.text

    refused = client.post(
        f"/web/issues/{issue_id}/sprint",
        data={"assign_to_active_sprint": "1", "sprint_id": ""},
        follow_redirects=False,
    )
    error = parse_qs(urlparse(refused.headers["location"]).query)["error"][0]
    assert error == "This project has no active sprint."
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["sprint_id"] is None


def test_assign_to_active_sprint_on_create_keeps_the_draft(
    client: TestClient,
    project: Json,
) -> None:
    planned = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Later"},
    ).json()
    active = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    client.post(f"/api/v1/sprints/{active['id']}/start")
    offered = client.get(f"/create?project={project['key']}")
    start = offered.text.index('for="issue-sprint"')
    field = offered.text[start : offered.text.index('for="issue-labels"', start)]
    assert "Assign to active sprint" in field
    assert f'data-keel-assign-sprint="{active["id"]}"' in field
    assert "formnovalidate" in field

    kept = client.post(
        "/web/issues",
        data={
            "assign_to_active_sprint": "1",
            "project_id": str(project["id"]),
            "type": "story",
            "title": "Hold this",
            "description": "Notes",
            "status": "in_progress",
            "priority": "p2",
            "assignee_query": "Tester",
            "sprint_id": str(planned["id"]),
            "labels": "urgent",
        },
    )
    assert kept.status_code == 200
    html = kept.text
    assert 'value="Hold this"' in html
    assert ">Notes<" in html
    assert 'value="in_progress" selected' in html or (
        'value="in_progress"selected' in html
    )
    assert 'value="p2" selected' in html or 'value="p2"selected' in html
    assert 'value="Tester"' in html
    assert f'value="{active["id"]}" selected' in html or (
        f'value="{active["id"]}"selected' in html
    )
    assert f'value="{planned["id"]}" selected' not in html
    assert 'value="urgent"' in html
    assert client.get(f"/api/v1/projects/{project['id']}/issues").json() == []

    created = client.post(
        "/web/issues",
        data={
            "project_id": str(project["id"]),
            "type": "story",
            "title": "Hold this",
            "sprint_id": str(active["id"]),
        },
        follow_redirects=False,
    )
    assert created.headers["location"] == "/issues/KEEL-1"
    filed = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]
    assert filed["sprint_id"] == active["id"]


def test_assign_to_me_on_create_keeps_the_draft(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        "/web/issues",
        data={"project_id": str(project["id"]), "type": "epic", "title": "Parent"},
        follow_redirects=False,
    )
    parent_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "One"},
    ).json()
    me = next(
        user
        for user in client.get("/api/v1/users").json()
        if user["display_name"] == "Tester"
    )
    offered = client.get(f"/create?project={project['key']}")
    assert "Assign to me" in offered.text
    assert f'data-keel-assign-me="{me["id"]}"' in offered.text
    assert "formnovalidate" in offered.text

    kept = client.post(
        "/web/issues",
        data={
            "assign_to_me": "1",
            "project_id": str(project["id"]),
            "type": "story",
            "title": "Hold this",
            "description": "Notes",
            "status": "in_progress",
            "priority": "p2",
            "parent_id": str(parent_id),
            "assignee_query": "not a person",
            "sprint_id": str(sprint["id"]),
            "start_at": "2026-11-01T09:00",
            "due_at": "2026-11-02T08:15",
            "estimate": "2h",
            "remaining": "90m",
            "labels": "urgent",
        },
    )
    assert kept.status_code == 200
    html = kept.text
    assert 'value="Hold this"' in html
    assert ">Notes<" in html
    assert 'value="in_progress" selected' in html or (
        'value="in_progress"selected' in html
    )
    assert 'value="p2" selected' in html or 'value="p2"selected' in html
    assert 'value="KEEL-1 — Parent"' in html
    assert 'value="Tester"' in html
    assert f'value="{sprint["id"]}" selected' in html or (
        f'value="{sprint["id"]}"selected' in html
    )
    assert 'value="2026-11-01T09:00"' in html
    assert 'value="2026-11-02T08:15"' in html
    assert 'value="2h"' in html
    assert 'value="90m"' in html
    assert 'value="urgent"' in html
    titles = [
        issue["title"]
        for issue in client.get(f"/api/v1/projects/{project['id']}/issues").json()
    ]
    assert titles == ["Parent"]

    created = client.post(
        "/web/issues",
        data={
            "project_id": str(project["id"]),
            "type": "story",
            "title": "Hold this",
            "assignee_query": "Tester",
        },
        follow_redirects=False,
    )
    assert created.headers["location"] == "/issues/KEEL-2"
    filed = next(
        issue
        for issue in client.get(f"/api/v1/projects/{project['id']}/issues").json()
        if issue["title"] == "Hold this"
    )
    assert filed["assignee_id"] == me["id"]


def test_status_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    response = client.post(
        f"/web/issues/{issue_id}/status",
        data={"status": "in_review", "next": "/issues/KEEL-1"},
        follow_redirects=False,
    )

    assert response.headers["location"] == "/issues/KEEL-1"
    page = client.get("/issues/KEEL-1")
    assert 'value="in_review" selected' in page.text or (
        'value="in_review"selected' in page.text
    )
    assert client.get(f"/api/v1/issues/{issue_id}").json()["status"] == "in_review"


def test_due_date_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    response = client.post(
        f"/web/issues/{issue_id}/due",
        data={"due_at": "2026-10-01T09:30"},
        follow_redirects=False,
    )

    assert response.headers["location"] == "/issues/KEEL-1"
    page = client.get("/issues/KEEL-1")
    assert 'value="2026-10-01T09:30"' in page.text
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["due_at"].startswith("2026-10-01T09:30")

    cleared = client.post(
        f"/web/issues/{issue_id}/due",
        data={"due_at": ""},
        follow_redirects=False,
    )
    assert cleared.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["due_at"] is None


def test_start_and_due_can_be_changed_together_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    response = client.post(
        f"/web/issues/{issue_id}/dates",
        data={"start_at": "2026-10-01T08:00", "due_at": "2026-10-01T17:00"},
        follow_redirects=False,
    )
    assert response.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["start_at"].startswith("2026-10-01T08:00")
    assert stored["due_at"].startswith("2026-10-01T17:00")

    refused = client.post(
        f"/web/issues/{issue_id}/dates",
        data={"start_at": "2026-10-02T08:00", "due_at": "2026-10-01T17:00"},
        follow_redirects=False,
    )
    assert refused.headers["location"].startswith("/issues/KEEL-1")
    page = client.get(refused.headers["location"])
    assert "Start cannot be after due" in page.text


def test_an_unreadable_due_date_returns_to_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    response = client.post(
        f"/web/issues/{issue_id}/due",
        data={"due_at": "next tuesday"},
        follow_redirects=False,
    )

    assert response.headers["location"].startswith("/issues/KEEL-1?error=")


def test_created_on_is_not_editable(client: TestClient, project: Json) -> None:
    submit_issue(client, project, title="Ready")

    page = client.get("/issues/KEEL-1")
    assert 'name="due_at"' in page.text
    assert "Created on" in page.text
    assert 'name="created_at"' not in page.text
    assert 'name="updated_at"' not in page.text


def test_type_and_description_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    typed = client.post(
        f"/web/issues/{issue_id}/type",
        data={"type": "epic"},
        follow_redirects=False,
    )
    assert typed.headers["location"] == "/issues/KEEL-1"
    described = client.post(
        f"/web/issues/{issue_id}/description",
        data={"description": "A **longer** note."},
        follow_redirects=False,
    )
    assert described.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["type"] == "epic"
    assert stored["description"] == "A **longer** note."
    page = client.get("/issues/KEEL-1")
    assert page.status_code == 200
    assert '<div class="keel-markdown">' not in page.text
    assert "A **longer** note." in page.text
    assert "<strong>longer</strong>" in page.text
    assert "data-keel-md-face" in page.text
    assert 'id="issue-description"' in page.text
    assert "Edit description" not in page.text
    assert "Add a description" not in page.text


def test_definition_of_done_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    page = client.get("/issues/KEEL-1")
    assert ">Definition of Done<" in page.text
    assert 'id="issue-definition-of-done"' in page.text
    assert "Add a definition of done" not in page.text
    description_at = page.text.index('data-keel-issue-panel="description"')
    done_at = page.text.index('data-keel-issue-panel="definition_of_done"')
    children_at = page.text.index('data-keel-issue-panel="children"')
    assert description_at < done_at < children_at

    saved = client.post(
        f"/web/issues/{issue_id}/definition-of-done",
        data={"definition_of_done": "- A **passing** build."},
        follow_redirects=False,
    )
    assert saved.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["definition_of_done"] == "- A **passing** build."

    page = client.get("/issues/KEEL-1")
    assert "- A **passing** build." in page.text
    assert "<strong>passing</strong>" in page.text
    assert "data-keel-md-face" in page.text
    assert 'id="issue-definition-of-done"' in page.text
    assert "Edit definition of done" not in page.text


def test_location_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    page = client.get("/issues/KEEL-1")
    assert ">Location<" in page.text
    assert 'name="location"' in page.text
    assert 'placeholder="Where will this happen?"' in page.text
    dates_at = page.text.index(">Dates<")
    description_at = page.text.index('data-keel-issue-panel="description"')
    done_at = page.text.index('data-keel-issue-panel="definition_of_done"')
    location_at = page.text.index(">Location<")
    estimate_at = page.text.index(">Estimate<")
    assert dates_at < description_at < done_at < location_at < estimate_at

    saved = client.post(
        f"/web/issues/{issue_id}/location",
        data={"location": "  Marina slip 2  "},
        follow_redirects=False,
    )
    assert saved.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["location"] == "Marina slip 2"
    again = client.get("/issues/KEEL-1")
    assert 'value="Marina slip 2"' in again.text


def test_target_release_is_edited_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    page = client.get("/issues/KEEL-1")
    assert ">Target Release<" in page.text
    assert 'name="target_release"' in page.text
    assert 'placeholder="Which release is this for?"' in page.text
    location_at = page.text.index(">Location<")
    release_at = page.text.index(">Target Release<")
    estimate_at = page.text.index(">Estimate<")
    assert location_at < release_at < estimate_at

    saved = client.post(
        f"/web/issues/{issue_id}/target-release",
        data={"target_release": "  2026.12  "},
        follow_redirects=False,
    )
    assert saved.headers["location"] == "/issues/KEEL-1"
    stored = client.get(f"/api/v1/issues/{issue_id}").json()
    assert stored["target_release"] == "2026.12"
    again = client.get("/issues/KEEL-1")
    assert 'value="2026.12"' in again.text


def test_parent_can_be_changed_from_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(client, project, title="Story")
    story_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[1]["id"]

    response = client.post(
        f"/web/issues/{story_id}/parent",
        data={"parent_id": str(epic_id)},
        follow_redirects=False,
    )
    assert response.headers["location"] == "/issues/KEEL-2"
    assert client.get(f"/api/v1/issues/{story_id}").json()["parent_id"] == epic_id

    illegal = client.post(
        f"/web/issues/{story_id}/type",
        data={"type": "epic"},
        follow_redirects=False,
    )
    assert illegal.headers["location"].startswith("/issues/KEEL-2?error=")


def test_the_project_homepage_shows_the_readme_instead_of_issue_dates(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Ready")
    page = client.get("/projects/KEEL")
    assert "README" in page.text
    assert "Due date" not in page.text
    assert "Created on" not in page.text


def test_effort_round_trips_through_shorthand(
    client: TestClient,
    project: Json,
) -> None:
    location = submit_issue(client, project, title="Sized", estimate="1h 30m")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    page = client.get(location)
    assert 'value="1h 30m"' in page.text
    assert client.get(f"/api/v1/issues/{issue_id}").json()["estimate_minutes"] == 90

    saved = client.post(
        f"/web/issues/{issue_id}/remaining",
        data={"remaining": "45m"},
        follow_redirects=False,
    )
    assert saved.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["remaining_minutes"] == 45
    assert 'value="45m"' in client.get("/issues/KEEL-1").text

    refused = client.post(
        f"/web/issues/{issue_id}/estimate",
        data={"estimate": "1h30"},
        follow_redirects=False,
    )
    assert refused.headers["location"].startswith("/issues/KEEL-1?error=")

    remaining_refused = client.post(
        f"/web/issues/{issue_id}/remaining",
        data={"remaining": "1h30"},
        follow_redirects=False,
    )
    assert remaining_refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert client.get(f"/api/v1/issues/{issue_id}").json()["remaining_minutes"] == 45

    spent = client.post(
        f"/web/issues/{issue_id}/spent",
        data={"spent": "30m"},
        follow_redirects=False,
    )
    assert spent.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["spent_minutes"] == 30
    assert 'value="30m"' in client.get("/issues/KEEL-1").text

    points = client.post(
        f"/web/issues/{issue_id}/points",
        data={"points": "5"},
        follow_redirects=False,
    )
    assert points.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["story_points"] == 5
    assert 'value="5"' in client.get("/issues/KEEL-1").text

    points_refused = client.post(
        f"/web/issues/{issue_id}/points",
        data={"points": "1.5"},
        follow_redirects=False,
    )
    assert points_refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert client.get(f"/api/v1/issues/{issue_id}").json()["story_points"] == 5

    impacted = client.post(
        f"/web/issues/{issue_id}/impact",
        data={"impact": "high"},
        follow_redirects=False,
    )
    assert impacted.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["impact"] == "high"
    assert 'value="high" selected' in client.get("/issues/KEEL-1").text

    impact_refused = client.post(
        f"/web/issues/{issue_id}/impact",
        data={"impact": "urgent"},
        follow_redirects=False,
    )
    assert impact_refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert client.get(f"/api/v1/issues/{issue_id}").json()["impact"] == "high"

    assessed = client.post(
        f"/web/issues/{issue_id}/risk-assessment",
        data={"risk_assessment": "high"},
        follow_redirects=False,
    )
    assert assessed.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["risk_assessment"] == "high"
    risk_page = client.get("/issues/KEEL-1").text
    assert 'id="issue-risk-assessment"' in risk_page
    assert 'name="risk_assessment"' in risk_page

    risk_refused = client.post(
        f"/web/issues/{issue_id}/risk-assessment",
        data={"risk_assessment": "urgent"},
        follow_redirects=False,
    )
    assert risk_refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert client.get(f"/api/v1/issues/{issue_id}").json()["risk_assessment"] == "high"

    valued = client.post(
        f"/web/issues/{issue_id}/business-value",
        data={"business_value": "13"},
        follow_redirects=False,
    )
    assert valued.headers["location"] == "/issues/KEEL-1"
    assert client.get(f"/api/v1/issues/{issue_id}").json()["business_value"] == 13
    assert 'value="13"' in client.get("/issues/KEEL-1").text

    value_refused = client.post(
        f"/web/issues/{issue_id}/business-value",
        data={"business_value": "1.5"},
        follow_redirects=False,
    )
    assert value_refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert client.get(f"/api/v1/issues/{issue_id}").json()["business_value"] == 13

    spent_refused = client.post(
        f"/web/issues/{issue_id}/spent",
        data={"spent": "1h30"},
        follow_redirects=False,
    )
    assert spent_refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert client.get(f"/api/v1/issues/{issue_id}").json()["spent_minutes"] == 30


def test_cost_round_trips_through_dollars(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get(f"/create?project={project['key']}")
    assert "Planned value (PV)" in page.text
    assert "Earned value (EV)" in page.text
    assert "Actual cost (AC)" in page.text
    assert 'value="$0.00 USD"' in page.text
    assert 'placeholder="12.50"' not in page.text

    location = submit_issue(
        client,
        project,
        title="Priced",
        planned_value="12.50",
        earned_value="$10",
        actual_cost="1,234.56",
    )
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    body = client.get(f"/api/v1/issues/{issue_id}").json()
    assert body["planned_value_cents"] == 1250
    assert body["earned_value_cents"] == 1000
    assert body["actual_cost_cents"] == 123456
    assert body["rollup"]["budget_at_completion_cents"] == 1250
    assert body["rollup"]["estimate_at_completion_cents"] == 123706
    assert body["rollup"]["schedule_performance_index"] == 0.8
    assert body["rollup"]["cost_performance_index"] == 0.0081

    detail = client.get(location)
    assert 'class="keel-fact-group"' in detail.text
    assert "keel-fact-group--cost" in detail.text
    assert 'value="$12.50 USD"' in detail.text
    assert "data-keel-money" in detail.text
    assert 'data-currency-code="USD"' in detail.text
    assert 'data-currency-symbol="$"' in detail.text
    assert 'value="$10.00 USD"' in detail.text
    assert 'value="$1,234.56 USD"' in detail.text
    assert 'id="issue-budget-at-completion" class="keel-readonly-value"' in detail.text
    assert (
        'id="issue-estimate-at-completion" class="keel-readonly-value">$1,237.06 USD<'
        in detail.text
    )
    assert (
        'id="issue-schedule-performance-index" class="keel-readonly-value">0.80<'
        in detail.text
    )
    assert 'type="text" readonly' not in detail.text

    saved = client.post(
        f"/web/issues/{issue_id}/actual-cost",
        data={"actual_cost": ""},
        follow_redirects=False,
    )
    assert saved.headers["location"] == "/issues/KEEL-1"
    cleared = client.get(f"/api/v1/issues/{issue_id}").json()
    assert cleared["actual_cost_cents"] is None
    assert cleared["rollup"]["cost_performance_index"] is None
    cleared_page = client.get("/issues/KEEL-1")
    assert (
        'name="actual_cost" type="text" inputmode="decimal" value="$0.00 USD"'
        in cleared_page.text
    )
    assert (
        'id="issue-estimate-at-completion" class="keel-readonly-value">$0.00 USD<'
        in cleared_page.text
    )
    assert (
        'id="issue-cost-performance-index" class="keel-readonly-value">N/A<'
        in cleared_page.text
    )
    assert "keel-form--readonly" not in cleared_page.text

    refused = client.post(
        f"/web/issues/{issue_id}/planned-value",
        data={"planned_value": "-4"},
        follow_redirects=False,
    )
    assert refused.headers["location"].startswith("/issues/KEEL-1?error=")
    assert (
        client.get(f"/api/v1/issues/{issue_id}").json()["planned_value_cents"] == 1250
    )


def test_a_blank_title_returns_to_the_issue_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, title="Keep me")
    issue_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]

    refused = client.post(
        f"/web/issues/{issue_id}/title",
        data={"title": "  "},
        follow_redirects=False,
    )
    assert refused.headers["location"].startswith("/issues/KEEL-1?error=")
    page = client.get(refused.headers["location"])
    assert "needs a title" in page.text
    assert client.get(f"/api/v1/issues/{issue_id}").json()["title"] == "Keep me"


def test_an_epic_page_shows_subtree_progress(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic", estimate="2h")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(
        client,
        project,
        type="story",
        title="Story",
        parent_id=str(epic_id),
        estimate="1h",
    )
    story_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[1]["id"]
    client.patch(f"/api/v1/issues/{story_id}", json={"status": "done"})

    page = client.get("/issues/KEEL-1")
    assert (
        "Including descendants: 3h estimate, 3h remaining, none time spent. "
        "1 of 1 done."
    ) in page.text
    assert 'value="2h"' in page.text


def test_an_epic_page_shows_cancelled_descendants_separately(
    client: TestClient,
    project: Json,
) -> None:
    submit_issue(client, project, type="epic", title="Epic", estimate="2h")
    epic_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[0]["id"]
    submit_issue(
        client,
        project,
        type="story",
        title="Dropped",
        parent_id=str(epic_id),
        estimate="1h",
        remaining="1h",
    )
    story_id = client.get(f"/api/v1/projects/{project['id']}/issues").json()[1]["id"]
    client.patch(f"/api/v1/issues/{story_id}", json={"status": "cancelled"})

    page = client.get("/issues/KEEL-1")
    assert (
        "Including descendants: 3h estimate, 2h remaining, none time spent. "
        "0 of 1 done, 1 cancelled." in page.text
    )


def test_create_can_set_labels_at_birth(client: TestClient, project: Json) -> None:
    created = client.post(
        "/web/issues",
        data={
            "project_id": str(project["id"]),
            "type": "story",
            "title": "Tagged",
            "labels": "Urgent, bug",
        },
        follow_redirects=False,
    )
    assert created.headers["location"] == "/issues/KEEL-1"
    page = client.get("/issues/KEEL-1")
    assert "bug" in page.text
    assert "urgent" in page.text
    assert 'name="labels"' in client.get(f"/create?project={project['key']}").text


def test_labels_can_be_added_and_removed_on_the_issue_page(
    client: TestClient,
    project: Json,
) -> None:
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Work"},
    ).json()
    added = client.post(
        f"/web/issues/{issue['id']}/labels",
        data={"name": "Urgent"},
        follow_redirects=False,
    )
    assert added.status_code == 303
    page = client.get("/issues/KEEL-1")
    assert "urgent" in page.text
    assert "Tester — labels none → urgent" in page.text
    catalog = client.get("/api/v1/labels").json()
    label_id = catalog[0]["id"]
    removed = client.post(
        f"/web/issues/{issue['id']}/labels/{label_id}/delete",
        follow_redirects=False,
    )
    assert removed.status_code == 303
    page = client.get("/issues/KEEL-1")
    assert "Tester — labels urgent → none" in page.text


def test_sprint_choices_omit_completed_sprints(
    client: TestClient,
    project: Json,
) -> None:
    past = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Past"},
    ).json()
    held = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Held", "sprint_id": past["id"]},
    ).json()
    client.patch(f"/api/v1/issues/{held['id']}", json={"status": "done"})
    client.post(f"/api/v1/sprints/{past['id']}/start")
    client.post(f"/api/v1/sprints/{past['id']}/complete")
    active = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    client.post(f"/api/v1/sprints/{active['id']}/start")
    client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Next"},
    )

    create = client.get(f"/create?project={project['key']}")
    assert "Now (Active)" in create.text
    assert "Next (Planned)" in create.text
    assert "Past (Completed)" not in create.text

    waiting = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    ).json()
    open_page = client.get(f"/issues/{project['key']}-{waiting['number']}")
    assert "Now (Active)" in open_page.text
    assert "Next (Planned)" in open_page.text
    assert "Past (Completed)" not in open_page.text

    held_page = client.get(f"/issues/{project['key']}-{held['number']}")
    assert "Past (Completed)" in held_page.text
    assert f'value="{past["id"]}" selected' in held_page.text

    assigned = client.post(
        f"/web/issues/{waiting['id']}/sprint",
        data={"sprint_id": str(past["id"])},
        follow_redirects=False,
    )
    assert assigned.status_code == 303
    assert "error=" not in assigned.headers["location"]
    moved = client.get(f"/api/v1/issues/{waiting['id']}").json()
    assert moved["sprint_id"] == past["id"]
