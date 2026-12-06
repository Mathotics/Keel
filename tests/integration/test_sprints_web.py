from datetime import date, timedelta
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


def test_a_sprint_page_does_not_catch_up_every_project(
    client: TestClient,
    project: Json,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caught: list[str] = []

    def stop(*_args: object, **_kwargs: object) -> None:
        caught.append("all")

    monkeypatch.setattr("keel.services.auto_sprint.advance_all", stop)
    page = client.get(f"/projects/{project['key']}/sprints")
    assert page.status_code == 200
    assert caught == []


def test_an_end_before_the_start_returns_to_the_form_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    page = client.get("/projects/KEEL/sprints")
    assert 'data-keel-range="start"' in page.text
    assert 'data-keel-range="end"' in page.text

    created = client.post(
        f"/web/projects/{project['id']}/sprints",
        data={
            "name": "Sprint 1",
            "starts_on": "2026-09-10",
            "ends_on": "2026-09-01",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    location = created.headers["location"]
    assert location.startswith("/projects/KEEL/sprints?error=")
    assert "cannot end before it starts" in client.get(location).text


def test_the_sprint_issue_table_pages_in_number_order(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    for number in range(1, 8):
        created = client.post(
            f"/api/v1/projects/{project['id']}/issues",
            json={
                "type": "story",
                "title": f"Sprint work {number}",
                "sprint_id": sprint["id"],
            },
        )
        assert created.status_code == 201

    page = client.get(f"/projects/KEEL/sprints/{sprint['id']}?size=5")

    assert page.status_code == 200
    assert "1–5 of 7" in page.text
    assert "Sprint work 1" in page.text
    assert "Sprint work 5" in page.text
    assert "Sprint work 6" not in page.text
    assert (
        f'href="/projects/KEEL/sprints/{sprint["id"]}?page=2&amp;size=5"' in page.text
    )
    assert "Issues per page" in page.text

    later = client.get(f"/projects/KEEL/sprints/{sprint['id']}?size=5&page=2")
    assert "6–7 of 7" in later.text
    assert "Sprint work 6" in later.text
    assert "Sprint work 7" in later.text
    assert "Sprint work 1" not in later.text
    assert 'aria-disabled="true">Next' in later.text


def test_saving_an_end_before_the_start_returns_to_the_sprint(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1", "starts_on": "2026-09-10"},
    ).json()

    page = client.get(f"/projects/KEEL/sprints/{sprint['id']}")
    assert 'min="2026-09-10"' in page.text

    saved = client.post(
        f"/web/sprints/{sprint['id']}/update",
        data={
            "name": "Sprint 1",
            "starts_on": "2026-09-10",
            "ends_on": "2026-09-01",
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    location = saved.headers["location"]
    assert location.startswith(f"/projects/KEEL/sprints/{sprint['id']}?error=")
    assert "cannot end before it starts" in client.get(location).text
    assert client.get(f"/api/v1/sprints/{sprint['id']}").json()["ends_on"] is None


def test_each_sprint_table_turns_its_own_pages(
    client: TestClient,
    project: Json,
) -> None:
    for day in range(1, 8):
        created = client.post(
            f"/api/v1/projects/{project['id']}/sprints",
            json={"name": f"Plan {day}", "starts_on": f"2026-09-{day:02d}"},
        )
        assert created.status_code == 201
    for day in range(1, 4):
        done = client.post(
            f"/api/v1/projects/{project['id']}/sprints",
            json={"name": f"Done {day}", "starts_on": f"2026-10-{day:02d}"},
        ).json()
        assert client.post(f"/api/v1/sprints/{done['id']}/start").status_code == 200
        assert client.post(f"/api/v1/sprints/{done['id']}/complete").status_code == 200

    page = client.get("/projects/KEEL/sprints?planned_size=5&completed_size=1")

    assert page.status_code == 200
    assert page.text.count("Sprints per page") == 3
    assert "Plan 1" in page.text
    assert "Plan 5" in page.text
    assert "Plan 6" not in page.text
    assert "Done 1" in page.text
    assert "Done 2" not in page.text
    assert "1–5 of 7" in page.text
    assert "1–1 of 3" in page.text
    assert "0 sprints" in page.text
    assert "planned_page=2" in page.text
    assert "planned_size=5" in page.text
    assert "completed_size=1" in page.text
    assert "active_size=20" in page.text
    assert 'id="sprint-size-planned"' in page.text
    assert 'id="sprint-size-active"' in page.text
    assert 'id="sprint-size-completed"' in page.text
    for count in (1, 5, 10, 20, 50, 100):
        assert f'value="{count}"' in page.text

    later = client.get(
        "/projects/KEEL/sprints"
        "?planned_size=5&planned_page=2&completed_size=1&completed_page=3"
    )
    assert "Plan 6" in later.text
    assert "Plan 7" in later.text
    assert "Plan 5" not in later.text
    assert "Done 3" in later.text
    assert "Done 1" not in later.text
    assert "6–7 of 7" in later.text
    assert "3–3 of 3" in later.text


def test_the_sprints_page_creates_and_lists_a_sprint(
    client: TestClient,
    project: Json,
) -> None:
    created = client.post(
        f"/web/projects/{project['id']}/sprints",
        data={"name": "Sprint 1", "goal": "Ship it", "starts_on": "2026-09-01"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    location = created.headers["location"]
    assert location.startswith("/projects/KEEL/sprints/")

    listing = client.get("/projects/KEEL/sprints")
    assert listing.status_code == 200
    assert "Sprint 1" in listing.text
    assert "Ship it" in listing.text
    assert "Plan a sprint" in listing.text


def test_the_backlog_pages_oldest_first(
    client: TestClient,
    project: Json,
) -> None:
    for number in range(1, 8):
        created = client.post(
            f"/api/v1/projects/{project['id']}/issues",
            json={"type": "story", "title": f"Backlog {number}"},
        )
        assert created.status_code == 201

    page = client.get("/projects/KEEL/backlog?size=5")

    assert page.status_code == 200
    assert "1–5 of 7" in page.text
    assert "Backlog 1" in page.text
    assert "Backlog 5" in page.text
    assert "Backlog 6" not in page.text
    assert 'href="/projects/KEEL/backlog?page=2&amp;size=5"' in page.text
    assert 'value="5" selected' in page.text
    assert "Issues per page" in page.text
    for count in (1, 5, 10, 20, 50, 100):
        assert f'value="{count}"' in page.text

    later = client.get("/projects/KEEL/backlog?size=5&page=2")
    assert "6–7 of 7" in later.text
    assert "Backlog 6" in later.text
    assert "Backlog 7" in later.text
    assert "Backlog 1" not in later.text
    assert 'aria-disabled="true">Next' in later.text


def test_the_backlog_offers_the_active_sprint_and_not_a_completed_one(
    client: TestClient,
    project: Json,
) -> None:
    past = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Past"},
    ).json()
    client.post(f"/api/v1/sprints/{past['id']}/start")
    client.post(f"/api/v1/sprints/{past['id']}/complete")
    active = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    client.post(f"/api/v1/sprints/{active['id']}/start")
    future = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Next"},
    ).json()
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    ).json()

    page = client.get("/projects/KEEL/backlog")
    assert "Now (Active)" in page.text
    assert "Next (Planned)" in page.text
    assert "Past" not in page.text

    scheduled = client.post(
        f"/web/issues/{issue['id']}/sprint",
        data={"sprint_id": str(active["id"]), "next": "/projects/KEEL/backlog"},
        follow_redirects=False,
    )
    assert scheduled.status_code == 303
    assert "Waiting" not in client.get("/projects/KEEL/backlog").text
    assert future["id"] != active["id"]


def test_the_backlog_says_when_no_sprint_can_be_assigned(
    client: TestClient,
    project: Json,
) -> None:
    past = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Past"},
    ).json()
    client.post(f"/api/v1/sprints/{past['id']}/start")
    client.post(f"/api/v1/sprints/{past['id']}/complete")
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    )

    page = client.get("/projects/KEEL/backlog")
    assert "No active or planned sprint" in page.text
    assert "Past" not in page.text


def test_the_backlog_schedules_an_issue_into_a_planned_sprint(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Sprint 1"},
    ).json()
    issue = client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Waiting"},
    ).json()

    page = client.get("/projects/KEEL/backlog")
    assert page.status_code == 200
    assert "Waiting" in page.text
    assert 'data-type="story"' in page.text
    assert "keel-chip keel-type" in page.text
    assert "data-keel-autosubmit" in page.text
    assert ">Schedule<" in page.text

    scheduled = client.post(
        f"/web/issues/{issue['id']}/sprint",
        data={"sprint_id": str(sprint["id"]), "next": "/projects/KEEL/backlog"},
        follow_redirects=False,
    )
    assert scheduled.status_code == 303
    assert scheduled.headers["location"] == "/projects/KEEL/backlog"
    assert "Waiting" not in client.get("/projects/KEEL/backlog").text


def test_starting_a_second_sprint_returns_to_the_page_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    first = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "One"},
    ).json()
    second = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Two"},
    ).json()
    client.post(f"/api/v1/sprints/{first['id']}/start")

    response = client.post(
        f"/web/sprints/{second['id']}/start",
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "error=" in response.headers["location"]
    page = client.get(response.headers["location"])
    assert "already has an active sprint" in page.text


def test_a_sprint_from_another_project_is_not_found(
    client: TestClient,
    project: Json,
) -> None:
    other = client.post("/api/v1/projects", json={"key": "SITE", "name": "Site"}).json()
    foreign = client.post(
        f"/api/v1/projects/{other['id']}/sprints",
        json={"name": "Site sprint"},
    ).json()

    assert (
        client.get(f"/projects/{project['key']}/sprints/{foreign['id']}").status_code
        == 404
    )


def test_completing_a_planned_sprint_returns_with_the_message(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Waiting"},
    ).json()

    response = client.post(
        f"/web/sprints/{sprint['id']}/complete",
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "error=" in response.headers["location"]
    page = client.get(response.headers["location"])
    assert "Only an active sprint can be completed." in page.text


def test_completing_an_empty_sprint_reports_nothing_to_carry(
    client: TestClient,
    project: Json,
) -> None:
    sprint = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    client.post(f"/api/v1/sprints/{sprint['id']}/start")

    response = client.post(
        f"/web/sprints/{sprint['id']}/complete",
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "notice=" in response.headers["location"]
    page = client.get(response.headers["location"])
    assert "No unfinished issues to carry." in page.text


def test_completing_with_unfinished_work_returns_them_to_the_backlog(
    client: TestClient,
    project: Json,
) -> None:
    current = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "One", "sprint_id": current["id"]},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Two", "sprint_id": current["id"]},
    )
    client.post(f"/api/v1/sprints/{current['id']}/start")

    response = client.post(
        f"/web/sprints/{current['id']}/complete",
        follow_redirects=False,
    )
    assert response.status_code == 303
    page = client.get(response.headers["location"])
    assert "2 unfinished issues returned to the backlog." in page.text


def test_completing_a_sprint_reports_the_carry_over(
    client: TestClient,
    project: Json,
) -> None:
    current = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Now"},
    ).json()
    nxt = client.post(
        f"/api/v1/projects/{project['id']}/sprints",
        json={"name": "Next", "starts_on": "2026-10-01"},
    ).json()
    assert nxt["name"] == "Next"
    client.post(
        f"/api/v1/projects/{project['id']}/issues",
        json={"type": "story", "title": "Carry me", "sprint_id": current["id"]},
    )
    client.post(f"/api/v1/sprints/{current['id']}/start")

    response = client.post(
        f"/web/sprints/{current['id']}/complete",
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "notice=" in response.headers["location"]
    page = client.get(response.headers["location"])
    assert "moved to Next" in page.text
    assert nxt["name"] == "Next"


def test_the_project_nav_names_backlog_and_sprints(
    client: TestClient,
    project: Json,
) -> None:
    header = (
        client.get("/projects/KEEL")
        .text.split("<header", 1)[1]
        .split("</header>", 1)[0]
    )
    assert 'href="/projects/KEEL/backlog"' in header
    assert 'href="/projects/KEEL/sprints"' in header
    assert "Backlog" in header
    assert "Sprints" in header


def test_the_sprints_page_shows_auto_sprint_status(
    client: TestClient,
    project: Json,
) -> None:
    client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"sprint_cadence": "weekly"},
    )
    page = client.get("/projects/KEEL/sprints")
    assert "Auto-sprint is on (Weekly)" in page.text
    assert "Next close:" in page.text


def test_the_sprints_page_shows_sprints_kept_in_advance(
    client: TestClient,
    project: Json,
) -> None:
    client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"sprint_cadence": "weekly", "sprint_ahead": 2},
    )
    page = client.get("/projects/KEEL/sprints")
    assert "Keeping 2 upcoming sprints planned." in page.text


def test_the_sprints_page_catches_up_an_overdue_window(
    client: TestClient,
    project: Json,
) -> None:
    client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"sprint_cadence": "weekly"},
    )
    active = client.get(
        f"/api/v1/projects/{project['id']}/sprints",
        params={"state": "active"},
    ).json()[0]
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    client.patch(
        f"/api/v1/sprints/{active['id']}",
        json={"starts_on": yesterday, "ends_on": yesterday},
    )

    page = client.get("/projects/KEEL/sprints")
    assert "Opened" in page.text
    assert "automatically" in page.text
    listed = client.get(
        f"/api/v1/projects/{project['id']}/sprints",
        params={"state": "completed"},
    ).json()
    assert listed[0]["id"] == active["id"]
