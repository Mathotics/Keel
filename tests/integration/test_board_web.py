from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.integration.conftest import TEST_PASSWORD

Json = dict[str, Any]


@pytest.fixture
def project(client: TestClient) -> Json:
    created: Json = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    return created


def _card_html(page_text: str, title: str) -> str:
    for chunk in page_text.split('class="keel-card"')[1:]:
        card = chunk.split("</article>", 1)[0]
        if title in card:
            return card
    raise AssertionError(f"No board card contained {title!r}")


def test_a_board_card_links_to_the_issue(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Ready"},
    )

    page = client.get("/projects/KEEL/board")
    card = page.text.split('class="keel-card"', 1)[1].split("</article>", 1)[0]
    assert 'class="keel-card__link"' in card
    assert 'href="/issues/KEEL-1"' in card
    assert 'draggable="false"' in card
    css = client.get("/assets/brand.css").text
    assert ".keel-card__link::after" in css
    assert "inset: 0" in css.split(".keel-card__link::after", 1)[1].split("}", 1)[0]


def test_board_cards_and_chips_use_type_colors(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Epic work"},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Story work"},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "subtask", "title": "Subtask work"},
    )

    page = client.get("/projects/KEEL/board")
    epic = _card_html(page.text, "Epic work")
    story = _card_html(page.text, "Story work")
    subtask = _card_html(page.text, "Subtask work")

    assert 'data-type="epic"' in epic
    assert 'data-type="story"' in story
    assert 'data-type="subtask"' in subtask
    assert 'class="keel-chip keel-type"' in epic
    assert 'class="keel-type" data-type="epic"' in page.text
    assert 'class="keel-type" data-type="story"' in page.text
    assert 'class="keel-type" data-type="subtask"' in page.text

    css = client.get("/assets/brand.css").text
    assert "--keel-type-epic: #0068b0" in css
    assert "--keel-type-story: #0f7a73" in css
    assert "--keel-type-subtask: #b86a00" in css
    assert ".keel-card[data-type]" in css
    assert ".keel-chip.keel-type[data-type]" in css


def test_the_board_page_renders_every_column(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Ready"},
    )

    page = client.get("/projects/KEEL/board")

    assert page.status_code == 200
    assert "To Do" in page.text
    assert "In Progress" in page.text
    assert "Cancelled" in page.text
    assert "KEEL-1" in page.text
    assert "Ready" in page.text
    assert "keel-priority--p4" in page.text
    assert ">P4<" in page.text
    assert 'action="/web/issues/' in page.text
    assert ">Move<" in page.text
    assert 'src="/assets/js/board.js"' in page.text


def test_a_story_card_links_to_its_epic_parent(
    client: TestClient,
    project: Json,
) -> None:
    epic = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Epic work"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Child story", "parent_id": epic["id"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Standalone"},
    )

    page = client.get("/projects/KEEL/board")
    child = _card_html(page.text, "Child story")
    standalone = _card_html(page.text, "Standalone")
    epic_card = _card_html(page.text, "Epic work")

    assert "Parent " in child
    assert 'class="keel-card__parent-link"' in child
    assert 'href="/issues/KEEL-1"' in child
    assert 'draggable="false"' in child.split("keel-card__parent-link", 1)[1]
    assert "No parent" not in child
    css = client.get("/assets/brand.css").text
    parent_rule = css.split(".keel-card__parent {")[-1].split("}", 1)[0]
    assert "z-index: 1" in parent_rule
    assert "Parent " not in standalone
    assert "keel-card__parent" not in standalone
    assert "Parent " not in epic_card
    assert "No parent" not in page.text


def test_a_subtask_card_links_to_its_story_parent(
    client: TestClient,
    project: Json,
) -> None:
    story = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Parent story"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "subtask", "title": "Child subtask", "parent_id": story["id"]},
    )

    page = client.get("/projects/KEEL/board")
    card = _card_html(page.text, "Child subtask")
    assert "Parent " in card
    assert 'href="/issues/KEEL-1"' in card.split("keel-card__parent-link", 1)[1]


def test_a_child_is_indented_under_its_parent(
    client: TestClient,
    project: Json,
) -> None:
    epic = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Epic work"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Later root"},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Child story", "parent_id": epic["id"]},
    )

    page = client.get("/projects/KEEL/board", params={"by": "status"})
    column = page.text.split('data-status="todo"', 1)[1].split("data-status=", 1)[0]
    assert column.index("KEEL-1") < column.index("KEEL-3") < column.index("KEEL-2")
    child = _card_html(page.text, "Child story")
    assert 'data-depth="1"' in child
    assert "Parent " in child
    assert 'href="/issues/KEEL-1"' in child
    assert "data-depth=" not in _card_html(page.text, "Later root")


def test_the_type_filter_still_shows_a_hidden_parent(
    client: TestClient,
    project: Json,
) -> None:
    epic = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Epic work"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Child story", "parent_id": epic["id"]},
    )

    page = client.get("/projects/KEEL/board", params={"type": "story"})
    card = _card_html(page.text, "Child story")

    assert "Epic work" not in page.text
    assert "Parent " in card
    assert 'href="/issues/KEEL-1"' in card


def test_separating_by_sprint_still_shows_a_parent_in_another_lane(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    epic = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Epic work", "sprint_id": sprint["id"]},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting child", "parent_id": epic["id"]},
    )

    page = client.get("/projects/KEEL/board", params={"by": "sprint"})
    first, rest = page.text.split("keel-board__lane-title", 1)[1].split(
        "keel-board__lane-title",
        1,
    )
    child = _card_html(rest, "Waiting child")

    assert "Sprint 1" in first
    assert "Epic work" in first
    assert "Waiting child" not in first
    assert "Unscheduled" in rest
    assert "Parent " in child
    assert 'href="/issues/KEEL-1"' in child


def test_the_type_filter_changes_what_the_board_queries(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "epic", "title": "Epic work"},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Story work"},
    )

    page = client.get("/projects/KEEL/board", params={"type": "epic"})

    assert "Epic work" in page.text
    assert "Story work" not in page.text
    assert 'value="epic" checked' in page.text or 'value="epic"checked' in page.text


def test_the_assignee_filter_changes_what_the_board_queries(
    client: TestClient,
    project: Json,
) -> None:
    ada = client.post(
        "/api/v1/users",
        json={
            "display_name": "Ada",
            "password": TEST_PASSWORD,
            "email": "ada@example.com",
        },
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Assigned to Ada", "assignee_id": ada["id"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Unassigned work"},
    )

    assigned = client.get("/projects/KEEL/board", params={"assignee": ada["id"]})
    by_name = client.get(
        "/projects/KEEL/board",
        params={"assignee": ada["display_name"]},
    )
    open_only = client.get("/projects/KEEL/board", params={"assignee": "unassigned"})

    assert assigned.status_code == 200
    assert "Assigned to Ada" in assigned.text
    assert "Unassigned work" not in assigned.text
    assert 'value="Ada"' in assigned.text
    assert by_name.status_code == 200
    assert "Assigned to Ada" in by_name.text
    assert "Unassigned work" not in by_name.text
    assert "Unassigned work" in open_only.text
    assert "Assigned to Ada" not in open_only.text
    assert 'value="Unassigned"' in open_only.text
    board = client.get("/projects/KEEL/board")
    assert 'name="assignee_add"' in board.text
    assert 'data-keel-lookup="users"' in board.text
    assert '<select name="assignee">' not in board.text


def test_the_sprint_filter_changes_what_the_board_queries(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    )

    scheduled = client.get("/projects/KEEL/board", params={"sprint": sprint["id"]})
    waiting = client.get("/projects/KEEL/board", params={"sprint": "unscheduled"})

    assert scheduled.status_code == 200
    assert "In sprint" in scheduled.text
    assert "Waiting" not in scheduled.text
    assert f'value="{sprint["id"]}" checked' in scheduled.text or (
        f'value="{sprint["id"]}"checked' in scheduled.text
    )

    assert "Waiting" in waiting.text
    assert "In sprint" not in waiting.text
    assert 'value="unscheduled" checked' in waiting.text or (
        'value="unscheduled"checked' in waiting.text
    )
    page = client.get("/projects/KEEL/board")
    assert 'name="sprint"' in page.text
    assert "Unscheduled" in page.text
    assert "Sprint 1" in page.text
    assert "Any sprint" not in page.text


def test_separating_by_sprint_puts_cards_in_lanes(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    )

    page = client.get("/projects/KEEL/board")
    assert page.status_code == 200
    assert "Separate by sprint" in page.text
    assert 'name="by" value="status"' in page.text
    assert 'name="by" value="sprint" checked' in page.text or (
        'name="by" value="sprint"checked' in page.text
    )
    assert 'class="keel-board__lane-title"' in page.text
    assert 'data-sprint-id="' in page.text

    first, rest = page.text.split("keel-board__lane-title", 1)[1].split(
        "keel-board__lane-title",
        1,
    )
    assert "Sprint 1" in first
    assert "In sprint" in first
    assert "Waiting" not in first
    assert "Unscheduled" in rest
    assert "Waiting" in rest
    assert "In sprint" not in rest

    explicit = client.get("/projects/KEEL/board", params={"by": "sprint"})
    assert 'class="keel-board__lane-title"' in explicit.text
    assert "Sprint 1" in explicit.text

    together = client.get("/projects/KEEL/board", params={"by": "status"})
    assert "keel-board__lane-title" not in together.text
    assert "data-sprint-id" not in together.text
    assert "In sprint" in together.text
    assert "Waiting" in together.text
    assert 'name="by" value="sprint"' in together.text
    assert 'name="by" value="sprint" checked' not in together.text
    assert 'name="by" value="sprint"checked' not in together.text


def test_the_board_filter_applies_when_the_menu_closes(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects/KEEL/board")
    assert 'class="keel-form keel-board__filter keel-filters"' in page.text
    assert "data-keel-autosubmit" not in page.text
    assert "keel-autosubmit__fallback" in page.text
    assert ">Apply<" in page.text

    master = client.get("/board")
    text = master.text
    assert text.index(">Sprint<") < text.index(">Project<") < text.index(">Label<")
    assert (
        text.index(">Label<")
        < text.index(">Start<")
        < text.index(">Due<")
        < text.index(">Reset all<")
    )
    assert 'class="keel-button keel-filters__reset" href="/board"' in text

    kept = client.get("/projects/KEEL/board", params={"by": "status", "type": "epic"})
    assert (
        'class="keel-button keel-filters__reset" href="/projects/KEEL/board?by=status"'
        in kept.text
    )


def test_the_fallback_form_moves_a_card(
    client: TestClient,
    project: Json,
) -> None:
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Ready"},
    ).json()

    response = client.post(
        f"/web/issues/{issue['id']}/status",
        data={"status": "in_progress", "next": "/projects/KEEL/board"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/projects/KEEL/board"
    moved = client.get(f"/api/v1/issues/{issue['id']}").json()
    assert moved["status"] == "in_progress"


def test_a_move_survives_a_reload(client: TestClient, project: Json) -> None:
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Ready"},
    ).json()
    client.patch(f"/api/v1/issues/{issue['id']}", json={"status": "blocked"})

    page = client.get("/projects/KEEL/board")
    blocked = page.text.split('data-status="blocked"', 1)[1].split(
        "data-status=",
        1,
    )[0]

    assert "KEEL-1" in blocked
    assert "Ready" in blocked


def test_the_board_shows_an_issue_own_estimate(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Sized", "estimate_minutes": 90},
    )
    page = client.get("/projects/KEEL/board")
    assert "1h 30m" in page.text
    assert "keel-card__estimate" in page.text


def test_the_project_page_links_to_the_board(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects/KEEL")
    assert 'href="/projects/KEEL/board"' in page.text


def test_the_top_bar_names_the_board_inside_a_project(
    client: TestClient,
    project: Json,
) -> None:
    header = (
        client.get("/projects/KEEL/board")
        .text.split("<header", 1)[1]
        .split(
            "</header>",
            1,
        )[0]
    )
    assert 'href="/projects/KEEL/board"' in header
    assert 'href="/projects/KEEL/backlog"' in header
    assert 'href="/projects/KEEL/sprints"' in header
    assert "Board" in header


def test_board_script_hides_only_its_own_fallback(client: TestClient) -> None:
    """The picker script runs on every page, so it must not hide the Move form."""
    script = client.get("/assets/js/board.js")
    assert script.status_code == 200
    assert 'addEventListener("drop"' in script.text
    assert "keel-card__link" in script.text
    assert "keel-card__parent-link" in script.text
    assert "data-keel-board" in script.text
    assert "/api/v1/issues/" in script.text
    assert "sprint_id" in script.text

    css = client.get("/assets/brand.css").text
    hidden = css.split("[data-keel-board] .keel-card__fallback", 1)[1].split(
        "}",
        1,
    )[0]
    assert "display: none" in hidden


def test_an_unknown_project_board_is_not_found(client: TestClient) -> None:
    assert client.get("/projects/NOPE/board").status_code == 404


def test_the_label_filter_changes_what_the_board_queries(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Tagged", "labels": ["urgent"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Bare"},
    )

    tagged = client.get("/projects/KEEL/board", params={"label": "urgent"})
    bare = client.get("/projects/KEEL/board", params={"label": "unlabeled"})
    assert "Tagged" in tagged.text
    assert "Bare" not in tagged.text
    assert 'class="keel-chip keel-label"' in tagged.text
    assert ">urgent<" in tagged.text
    assert "Bare" in bare.text
    assert "Tagged" not in bare.text
    page = client.get("/projects/KEEL/board")
    assert 'placeholder="Any label"' in page.text
    assert 'data-keel-lookup="labels"' in page.text


def test_the_master_board_is_reachable_without_a_project(client: TestClient) -> None:
    header = client.get("/").text.split("<header", 1)[1].split("</header>", 1)[0]
    assert 'href="/board"' in header
    assert "Board" in header.split("<nav", 1)[1].split("</nav>", 1)[0]
    page = client.get("/board")
    assert page.status_code == 200
    assert "<h1>Board</h1>" in page.text
    assert "Nothing to show yet." in page.text
    assert 'href="/projects"' in page.text
    header = page.text.split("<header", 1)[1].split("</header>", 1)[0]
    assert 'href="/projects/KEEL/backlog"' not in header


def test_the_master_board_mixes_projects_and_hides_completed_sprint_closed_work(
    client: TestClient,
) -> None:
    keel = client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"}).json()
    house = client.post(
        "/api/v1/projects",
        json={"key": "HOUSE", "name": "House"},
    ).json()
    past = client.post(
        f"/api/v1/projects/{keel['id']}/sprints",
        json={"name": "Past"},
    ).json()
    finished = client.post(
        f"/api/v1/projects/{keel['id']}/issues",
        json={"type": "story", "title": "Finished past", "sprint_id": past["id"]},
    ).json()
    client.patch(f"/api/v1/issues/{finished['id']}", json={"status": "done"})
    client.post(f"/api/v1/sprints/{past['id']}/start")
    client.post(f"/api/v1/sprints/{past['id']}/complete")
    client.post(
        f"/api/v1/projects/{keel['id']}/issues",
        json={"type": "story", "title": "Keel work"},
    )
    client.post(
        f"/api/v1/projects/{house['id']}/issues",
        json={"type": "story", "title": "House work"},
    )

    page = client.get("/board")
    assert page.status_code == 200
    assert "Keel work" in page.text
    assert "House work" in page.text
    assert "Finished past" not in page.text
    assert "KEEL / Past (Completed)" not in page.text
    project_board = client.get("/projects/KEEL/board")
    assert "Finished past" not in project_board.text
    assert "Past (Completed)" not in project_board.text
    assert "Past" in client.get("/projects/KEEL/sprints").text
    assert 'placeholder="Any project"' in page.text
    assert 'name="project_add"' in page.text
    assert 'data-keel-lookup="projects"' in page.text
    assert 'data-keel-lookup="projects"' not in project_board.text
    by_name = client.get("/board", params={"project": "House"})
    assert "House work" in by_name.text
    assert "Keel work" not in by_name.text
    assert 'value="HOUSE — House"' in by_name.text
    unknown = client.get("/board", params={"project": "nope"})
    assert unknown.status_code == 200
    assert "Choose a project from the list." in unknown.text
    assert "Keel work" in unknown.text
    assert "KEEL / Past" not in page.text
    header = page.text.split("<header", 1)[1].split("</header>", 1)[0]
    assert 'href="/board"' in header
    find = header.split("keel-find", 1)[1].split("</form>", 1)[0]
    assert 'name="project"' not in find


def test_the_master_board_project_filter_and_prefixed_sprint_lanes(
    client: TestClient,
) -> None:
    keel = client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"}).json()
    house = client.post(
        "/api/v1/projects",
        json={"key": "HOUSE", "name": "House"},
    ).json()
    keel_sprint = client.post(
        f"/api/v1/projects/{keel['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    house_sprint = client.post(
        f"/api/v1/projects/{house['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{keel['id']}/issues",
        json={"type": "story", "title": "Keel card", "sprint_id": keel_sprint["id"]},
    )
    client.post(
        f"/api/v1/projects/{house['id']}/issues",
        json={"type": "story", "title": "House card", "sprint_id": house_sprint["id"]},
    )

    filtered = client.get("/board", params={"project": "HOUSE"})
    assert "House card" in filtered.text
    assert "Keel card" not in filtered.text
    assert 'value="HOUSE — House"' in filtered.text
    assert "HOUSE / Sprint 1" in filtered.text
    assert "KEEL / Sprint 1" not in filtered.text

    lanes = client.get("/board", params={"by": "sprint"})
    assert "HOUSE / Sprint 1" in lanes.text
    assert "KEEL / Sprint 1" in lanes.text
    assert 'data-sprint-id="' in lanes.text


def test_the_fallback_form_returns_to_the_master_board(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Ready"},
    ).json()
    response = client.post(
        f"/web/issues/{issue['id']}/status",
        data={"status": "in_progress", "next": "/board"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/board"


def _lane(page: str, key: str) -> str:
    marker = f'data-keel-board-lane="{key}"'
    start = page.index(marker)
    open_at = page.rindex("<details", 0, start)
    return page[open_at : page.index("</details>", start)]


def test_sprint_rows_are_open_disclosures_with_a_count(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    )

    page = client.get("/projects/KEEL/board")
    lane = _lane(page.text, str(sprint["id"]))
    assert " open" in lane.split(">", 1)[0]
    assert '<h2 class="keel-board__lane-title">Sprint 1 (Planned)</h2>' in lane
    assert 'class="keel-board-lane__count">1<' in lane
    assert "Minimize" in lane
    assert "Remove" in lane
    assert 'action="/web/board-lanes"' in page.text
    assert 'action="/web/board-lanes/hide"' in page.text
    assert 'name="next" value="/projects/KEEL/board"' in page.text

    together = client.get("/projects/KEEL/board", params={"by": "status"})
    assert "data-keel-board-lane" not in together.text
    assert 'action="/web/board-lanes"' not in together.text
    assert "Add a sprint" not in together.text
    assert "Minimize" in _filters_summary(together.text)
    assert "In sprint" in together.text


def test_the_board_lane_cookie_closes_a_sprint_and_keeps_its_cards(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    )
    client.cookies.set("keel_board_lanes", f"{sprint['id']}.nope")

    page = client.get("/projects/KEEL/board")
    lane = _lane(page.text, str(sprint["id"]))
    assert " open" not in lane.split(">", 1)[0]
    assert "Sprint 1 (Planned)" in lane
    assert "In sprint" in lane
    assert "Expand" in lane


def test_minimizing_a_sprint_sets_the_cookie_and_returns_to_the_board(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    )
    response = client.post(
        "/web/board-lanes",
        data={
            "collapsed": f"{sprint['id']}.nope",
            "next": "/projects/KEEL/board?by=sprint",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/projects/KEEL/board?by=sprint"
    assert response.cookies["keel_board_lanes"] == str(sprint["id"])
    page = client.get("/projects/KEEL/board")
    assert " open" not in _lane(page.text, str(sprint["id"])).split(">", 1)[0]

    refused = client.post(
        "/web/board-lanes",
        data={"collapsed": str(sprint["id"]), "next": "https://evil.example"},
        follow_redirects=False,
    )
    assert refused.headers["location"] == "/"
    assert client.cookies["keel_board_lanes"] == str(sprint["id"])


def test_folding_one_page_keeps_a_sprint_that_is_not_on_it(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.cookies.set("keel_board_lanes", str(sprint["id"]))
    response = client.post(
        "/web/board-lanes",
        data={
            "collapsed": "",
            "present": f"unscheduled-{project['id']}",
            "next": "/projects/KEEL/board",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.cookies["keel_board_lanes"] == str(sprint["id"])


def test_removing_a_sprint_hides_it_until_it_is_added(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    )
    removed = client.post(
        "/web/board-lanes/hide",
        data={"lane": str(sprint["id"]), "next": "/projects/KEEL/board"},
        follow_redirects=False,
    )
    assert removed.status_code == 303
    assert removed.headers["location"] == "/projects/KEEL/board"
    assert removed.cookies["keel_board_hidden"] == str(sprint["id"])

    page = client.get("/projects/KEEL/board")
    assert '<h2 class="keel-board__lane-title">Sprint 1 (Planned)</h2>' not in page.text
    assert "In sprint" not in page.text
    assert "Add a sprint" in page.text
    assert f'value="{sprint["id"]}">Sprint 1 (Planned)</option>' in page.text

    master = client.get("/board")
    assert (
        '<h2 class="keel-board__lane-title">KEEL / Sprint 1 (Planned)</h2>'
        not in master.text
    )
    assert "In sprint" not in master.text

    added = client.post(
        "/web/board-lanes/show",
        data={"lane": str(sprint["id"]), "next": "/projects/KEEL/board"},
        follow_redirects=False,
    )
    assert added.status_code == 303
    restored = client.get("/projects/KEEL/board")
    assert '<h2 class="keel-board__lane-title">Sprint 1 (Planned)</h2>' in restored.text
    assert "In sprint" in restored.text
    assert "Add a sprint" not in restored.text


def test_hiding_unscheduled_on_a_project_leaves_the_master_row(
    client: TestClient,
    project: Json,
) -> None:
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    )
    removed = client.post(
        "/web/board-lanes/hide",
        data={
            "lane": f"unscheduled-{project['id']}",
            "next": "/projects/KEEL/board",
        },
        follow_redirects=False,
    )
    assert removed.cookies["keel_board_hidden"] == f"unscheduled-{project['id']}"
    page = client.get("/projects/KEEL/board")
    assert "Every sprint is hidden." in page.text
    assert '<h2 class="keel-board__lane-title">Unscheduled</h2>' not in page.text
    assert "Waiting" not in page.text
    assert 'value="unscheduled-' in page.text

    master = client.get("/board")
    assert _lane(master.text, "unscheduled")
    assert "Waiting" in master.text


def test_a_status_move_keeps_a_collapsed_sprint(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "In sprint", "sprint_id": sprint["id"]},
    ).json()
    client.cookies.set("keel_board_lanes", str(sprint["id"]))
    response = client.post(
        f"/web/issues/{issue['id']}/status",
        data={"status": "in_progress", "next": "/projects/KEEL/board"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    page = client.get("/projects/KEEL/board")
    assert " open" not in _lane(page.text, str(sprint["id"])).split(">", 1)[0]
    assert "In Progress" in page.text


def test_board_columns_fill_the_row(client: TestClient) -> None:
    css = client.get("/assets/brand.css").text
    board = css.split(".keel-board {", 1)[1].split("}", 1)[0]
    assert "align-items: stretch" in board
    assert "align-items: flex-start" not in board
    assert "overflow-x" not in board
    column = css.split(".keel-board__column {", 1)[1].split("}", 1)[0]
    assert "flex-direction: column" in column
    cards = css.split(".keel-board__cards {", 1)[1].split("}", 1)[0]
    assert "flex: 1 1 auto" in cards
    heading = css.split(".keel-board__heading {", 1)[1].split("}", 1)[0]
    assert "position: sticky" in heading
    assert "top: 0" in heading
    filters = css.split(".keel-board-filters {", 1)[1].split("}", 1)[0]
    assert "position: sticky" in filters
    assert "left: 0" in filters
    assert "top:" not in filters
    page = client.get("/board")
    html = page.text
    assert 'class="keel-page-board"' in html
    scroll_at = html.index('class="keel-board-scroll"')
    assert html.index("<h1>") < scroll_at < html.index("data-keel-board-filters")
    assert html.index("data-keel-board-filters") < html.index('class="keel-board"')


def test_board_script_persists_a_sprint_disclosure(client: TestClient) -> None:
    script = client.get("/assets/js/board.js")
    assert "/web/board-lanes" in script.text
    assert "keelBoardLane" in script.text
    css = client.get("/assets/brand.css").text
    hidden = css.split("[data-keel-board] .keel-board-lane__fallback", 1)[1].split(
        "}",
        1,
    )[0]
    assert "display: none" in hidden
    assert script.text.index("/web/board-filters") < script.text.index(
        "if (!lanes.length)"
    )


def _filters_tag(html: str) -> str:
    marker = "data-keel-board-filters"
    index = html.index(marker)
    start = html.rfind("<details", 0, index)
    return html[start : html.index(">", index) + 1]


def _filters_summary(html: str) -> str:
    tag = _filters_tag(html)
    start = html.index(tag)
    return html[start : html.index("</summary>", start)]


def test_the_board_filter_bar_minimizes_and_stays_minimized(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects/KEEL/board")
    summary = _filters_summary(page.text)
    assert " open" in summary
    assert "Filters" in summary
    assert "Minimize" in summary
    assert 'action="/web/board-filters"' in summary

    folded = client.post(
        "/web/board-filters",
        data={"collapsed": "filters.nope", "next": "/projects/KEEL/board?by=status"},
        follow_redirects=False,
    )
    assert folded.status_code == 303
    assert folded.headers["location"] == "/projects/KEEL/board?by=status"
    assert folded.cookies["keel_board_filters"] == "filters"

    again = client.get("/projects/KEEL/board").text
    assert " open" not in _filters_tag(again)
    assert "Expand" in _filters_summary(again)
    assert 'class="keel-form keel-board__filter keel-filters"' in again
    master = client.get("/board").text
    assert " open" not in _filters_tag(master)

    calendar = client.get("/calendar").text
    assert "data-keel-board-filters" not in calendar

    refused = client.post(
        "/web/board-filters",
        data={"collapsed": "", "next": "https://evil.example"},
        follow_redirects=False,
    )
    assert refused.headers["location"] == "/"
    opened = client.get("/board").text
    assert " open" in _filters_tag(opened)
    assert "Minimize" in _filters_summary(opened)

    css = client.get("/assets/brand.css").text
    hidden = css.split("[data-keel-board] .keel-board-filters__fallback", 1)[1].split(
        "}",
        1,
    )[0]
    assert "display: none" in hidden
