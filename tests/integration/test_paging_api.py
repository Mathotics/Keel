"""JSON collections return one page and say how many rows exist."""

from typing import Any

from fastapi.testclient import TestClient


def _project(client: TestClient) -> int:
    response = client.post("/api/v1/projects", json={"key": "PAGE", "name": "Paging"})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def _issue(
    client: TestClient,
    project_id: int,
    title: str,
    **extra: object,
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={"type": "story", "title": title, **extra},
    )
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


def test_issue_pages_keep_the_array_and_report_the_total(client: TestClient) -> None:
    project_id = _project(client)
    for number in range(1, 4):
        _issue(client, project_id, f"Item {number}")

    first = client.get(f"/api/v1/projects/{project_id}/issues?limit=2")
    assert first.status_code == 200
    assert [row["number"] for row in first.json()] == [1, 2]
    assert first.headers["x-total-count"] == "3"
    assert first.headers["x-limit"] == "2"
    assert first.headers["x-offset"] == "0"

    second = client.get(f"/api/v1/projects/{project_id}/issues?limit=2&offset=2")
    assert [row["number"] for row in second.json()] == [3]
    assert second.headers["x-total-count"] == "3"

    past = client.get(f"/api/v1/projects/{project_id}/issues?offset=9")
    assert past.json() == []
    assert past.headers["x-total-count"] == "3"
    assert past.headers["x-limit"] == "100"


def test_limit_above_the_cap_is_rejected(client: TestClient) -> None:
    project_id = _project(client)
    response = client.get(f"/api/v1/projects/{project_id}/issues?limit=201")
    assert response.status_code == 422


def test_board_backlog_and_completion_times_page(client: TestClient) -> None:
    project_id = _project(client)
    done = _issue(client, project_id, "Finished", status="done")
    _issue(client, project_id, "Open")

    board = client.get(f"/api/v1/projects/{project_id}/board?limit=1")
    assert board.status_code == 200
    assert board.headers["x-total-count"] == "2"
    cards = [
        issue["id"] for column in board.json()["columns"] for issue in column["issues"]
    ]
    assert len(cards) == 1

    backlog = client.get(f"/api/v1/projects/{project_id}/backlog?limit=1")
    assert backlog.headers["x-total-count"] == "1"
    assert len(backlog.json()) == 1

    times = client.get(f"/api/v1/projects/{project_id}/completion-times?limit=1")
    assert times.headers["x-total-count"] == "1"
    assert times.json()[0]["issue_id"] == done["id"]


def test_sprints_comments_history_users_and_series_page(client: TestClient) -> None:
    project_id = _project(client)
    issue = _issue(client, project_id, "Noted")
    for name in ("One", "Two"):
        created = client.post(
            f"/api/v1/projects/{project_id}/sprints",
            json={"name": name, "goal": "", "starts_on": None, "ends_on": None},
        )
        assert created.status_code == 201, created.text
    comment = client.post(
        f"/api/v1/issues/{issue['id']}/comments",
        json={"body": "A note"},
    )
    assert comment.status_code == 201, comment.text
    renamed = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"title": "Noted again"},
    )
    assert renamed.status_code == 200, renamed.text

    sprints = client.get(f"/api/v1/projects/{project_id}/sprints?limit=1")
    assert sprints.headers["x-total-count"] == "2"
    assert len(sprints.json()) == 1

    comments = client.get(f"/api/v1/issues/{issue['id']}/comments?limit=1&offset=1")
    assert comments.headers["x-total-count"] == "1"
    assert comments.json() == []

    history = client.get(f"/api/v1/issues/{issue['id']}/history?limit=1")
    assert int(history.headers["x-total-count"]) >= 1
    assert len(history.json()) == 1

    users = client.get("/api/v1/users?limit=1")
    assert int(users.headers["x-total-count"]) >= 1
    assert len(users.json()) == 1

    series = client.get(f"/api/v1/projects/{project_id}/series?limit=1")
    assert series.headers["x-total-count"] == "0"
    assert series.json() == []

    notices = client.get("/api/v1/notifications?limit=1")
    assert notices.status_code == 200
    assert notices.headers["x-has-unread"] == "0"
    assert notices.headers["x-total-count"] == "0"
