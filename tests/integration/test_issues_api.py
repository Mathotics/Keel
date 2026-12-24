from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.integration.conftest import TEST_PASSWORD


@pytest.fixture
def project_id(client: TestClient) -> int:
    response = client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"})
    return int(response.json()["id"])


def create_issue(
    client: TestClient,
    project_id: int,
    **body: object,
) -> dict[str, Any]:
    payload = {"type": "story", "title": "Something", **body}
    response = client.post(f"/api/v1/projects/{project_id}/issues", json=payload)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


def test_completion_times_lists_issues_born_done(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id, title="Finished", status="done")
    open_issue = create_issue(client, project_id, title="Still open")

    response = client.get(f"/api/v1/projects/{project_id}/completion-times")

    assert response.status_code == 200
    rows = response.json()
    assert [row["issue_id"] for row in rows] == [issue["id"]]
    assert rows[0]["completed_at"]
    assert open_issue["id"] not in {row["issue_id"] for row in rows}


def test_a_created_issue_carries_its_key(client: TestClient, project_id: int) -> None:
    issue = create_issue(client, project_id)

    assert issue["key"] == "KEEL-1"
    assert issue["number"] == 1
    assert issue["status"] == "todo"
    assert issue["priority"] == "p4"


def test_a_repeated_client_key_returns_the_original_issue(
    client: TestClient,
    project_id: int,
) -> None:
    key = "c" * 32
    first = create_issue(client, project_id, title="Once", client_key=key)
    second = create_issue(client, project_id, title="Twice", client_key=key)
    third = create_issue(client, project_id, title="Next")

    assert second["id"] == first["id"]
    assert second["title"] == "Once"
    assert third["number"] == 2
    titles = [
        item["title"]
        for item in client.get(f"/api/v1/projects/{project_id}/issues").json()
    ]
    assert titles == ["Once", "Next"]


def test_a_malformed_client_key_is_a_coded_error(
    client: TestClient,
    project_id: int,
) -> None:
    response = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={"type": "story", "title": "Nope", "client_key": "short"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "issue.invalid"


def test_definition_of_done_defaults_to_blank_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["definition_of_done"] == ""

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"definition_of_done": "  Reviewed and deployed.  "},
    ).json()
    assert updated["definition_of_done"] == "Reviewed and deployed."
    assert updated["description"] == ""

    seeded = create_issue(
        client,
        project_id,
        title="Seeded",
        definition_of_done="Merged to main.",
    )
    assert seeded["definition_of_done"] == "Merged to main."

    history = client.get(f"/api/v1/issues/{issue['id']}/history").json()
    assert [row["field"] for row in history] == ["definition of done"]
    assert history[0]["to_value"] == "Reviewed and deployed."


def test_location_defaults_to_blank_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["location"] == ""

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"location": "  The shed  "},
    ).json()
    assert updated["location"] == "The shed"

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"location": "   "},
    ).json()
    assert cleared["location"] == ""

    seeded = create_issue(client, project_id, title="Seeded", location="Marina")
    assert seeded["location"] == "Marina"

    history = client.get(f"/api/v1/issues/{issue['id']}/history").json()
    assert [(row["field"], row["from_value"], row["to_value"]) for row in history] == [
        ("location", "none", "The shed"),
        ("location", "The shed", "none"),
    ]

    too_long = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"location": "x" * 301},
    )
    assert too_long.status_code == 422


def test_target_release_defaults_to_blank_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["target_release"] == ""

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"target_release": "  2026.12  "},
    ).json()
    assert updated["target_release"] == "2026.12"

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"target_release": "   "},
    ).json()
    assert cleared["target_release"] == ""

    seeded = create_issue(client, project_id, title="Seeded", target_release="Spring")
    assert seeded["target_release"] == "Spring"

    history = client.get(f"/api/v1/issues/{issue['id']}/history").json()
    assert [(row["field"], row["from_value"], row["to_value"]) for row in history] == [
        ("target release", "none", "2026.12"),
        ("target release", "2026.12", "none"),
    ]

    too_long = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"target_release": "x" * 301},
    )
    assert too_long.status_code == 422


def test_approver_defaults_to_unset_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["approver_id"] is None
    tester = client.get("/api/v1/users").json()[0]

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"approver_id": tester["id"]},
    ).json()
    assert updated["approver_id"] == tester["id"]

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"approver_id": None},
    ).json()
    assert cleared["approver_id"] is None

    seeded = create_issue(
        client, project_id, title="Needs a nod", approver_id=tester["id"]
    )
    assert seeded["approver_id"] == tester["id"]

    refused = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"approver_id": 999},
    )
    assert refused.status_code == 404


def test_impact_defaults_to_unset_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["impact"] is None

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"impact": "high"},
    ).json()
    assert updated["impact"] == "high"

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"impact": None},
    ).json()
    assert cleared["impact"] is None

    seeded = create_issue(client, project_id, title="Severe", impact="critical")
    assert seeded["impact"] == "critical"

    refused = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"impact": "urgent"},
    )
    assert refused.status_code == 422


def test_risk_assessment_defaults_to_unset_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["risk_assessment"] is None

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"risk_assessment": "high"},
    ).json()
    assert updated["risk_assessment"] == "high"

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"risk_assessment": None},
    ).json()
    assert cleared["risk_assessment"] is None

    seeded = create_issue(
        client, project_id, title="Likely", risk_assessment="critical"
    )
    assert seeded["risk_assessment"] == "critical"

    refused = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"risk_assessment": "urgent"},
    )
    assert refused.status_code == 422


def test_business_value_defaults_to_unset_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["business_value"] is None

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"business_value": 13},
    ).json()
    assert updated["business_value"] == 13

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"business_value": None},
    ).json()
    assert cleared["business_value"] is None

    seeded = create_issue(client, project_id, title="Valued", business_value=8)
    assert seeded["business_value"] == 8

    refused = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"business_value": -1},
    )
    assert refused.status_code == 422


def test_the_reporter_defaults_to_the_acting_user(
    client: TestClient,
    project_id: int,
) -> None:
    users = client.get("/api/v1/users").json()
    issue = create_issue(client, project_id)

    assert issue["reporter_id"] == users[0]["id"]


def test_the_reporter_follows_the_user_header(
    client: TestClient,
    project_id: int,
) -> None:
    ada = client.post(
        "/api/v1/users",
        json={
            "display_name": "Ada",
            "password": TEST_PASSWORD,
            "email": "ada@example.com",
        },
    ).json()
    granted = client.post(
        f"/web/projects/{project_id}/access/{ada['id']}",
        data={"role": "contributor"},
        follow_redirects=False,
    )
    assert granted.status_code == 303, granted.text

    client.post(
        "/login",
        data={"username": "Ada", "password": TEST_PASSWORD},
        follow_redirects=False,
    )
    response = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={"type": "story", "title": "Something"},
    )
    assert response.json()["reporter_id"] == ada["id"]


def test_an_illegal_parent_type_is_refused(
    client: TestClient,
    project_id: int,
) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic")

    response = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={"type": "subtask", "title": "Subtask", "parent_id": epic["id"]},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "issue.invalid_parent_type"


def test_a_parent_in_another_project_is_refused(client: TestClient) -> None:
    keel = client.post("/api/v1/projects", json={"key": "KEEL", "name": "Keel"}).json()
    site = client.post("/api/v1/projects", json={"key": "SITE", "name": "Site"}).json()
    epic = create_issue(client, site["id"], type="epic", title="Epic")

    response = client.post(
        f"/api/v1/projects/{keel['id']}/issues",
        json={"type": "story", "title": "Story", "parent_id": epic["id"]},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "issue.invalid_parent"


def test_a_full_hierarchy_can_be_built(client: TestClient, project_id: int) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic")
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Story",
        parent_id=epic["id"],
    )
    subtask = create_issue(
        client,
        project_id,
        type="subtask",
        title="Subtask",
        parent_id=story["id"],
    )

    children = client.get(f"/api/v1/issues/{story['id']}/children").json()
    assert [child["id"] for child in children] == [subtask["id"]]
    assert [issue["key"] for issue in (epic, story, subtask)] == [
        "KEEL-1",
        "KEEL-2",
        "KEEL-3",
    ]


def test_a_patch_changes_only_what_it_names(
    client: TestClient,
    project_id: int,
) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic")
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Story",
        parent_id=epic["id"],
    )

    updated = client.patch(
        f"/api/v1/issues/{story['id']}",
        json={"status": "in_progress"},
    ).json()

    assert updated["status"] == "in_progress"
    assert updated["parent_id"] == epic["id"]
    assert updated["title"] == "Story"


def test_an_explicit_null_clears_the_parent(
    client: TestClient,
    project_id: int,
) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic")
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Story",
        parent_id=epic["id"],
    )

    updated = client.patch(
        f"/api/v1/issues/{story['id']}",
        json={"parent_id": None},
    ).json()
    assert updated["parent_id"] is None


def test_the_list_endpoint_filters(client: TestClient, project_id: int) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic")
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Story",
        parent_id=epic["id"],
    )

    by_type = client.get(
        f"/api/v1/projects/{project_id}/issues",
        params={"type": "story"},
    ).json()
    by_parent = client.get(
        f"/api/v1/projects/{project_id}/issues",
        params={"parent_id": epic["id"]},
    ).json()
    by_status = client.get(
        f"/api/v1/projects/{project_id}/issues",
        params={"status": "done"},
    ).json()

    assert [issue["id"] for issue in by_type] == [story["id"]]
    assert [issue["id"] for issue in by_parent] == [story["id"]]
    assert by_status == []


def test_deleting_a_parent_is_refused(client: TestClient, project_id: int) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic")
    create_issue(client, project_id, type="story", title="Story", parent_id=epic["id"])

    response = client.delete(f"/api/v1/issues/{epic['id']}")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "issue.has_children"


def test_deleting_a_leaf_succeeds(client: TestClient, project_id: int) -> None:
    issue = create_issue(client, project_id)

    assert client.delete(f"/api/v1/issues/{issue['id']}").status_code == 204
    assert client.get(f"/api/v1/issues/{issue['id']}").status_code == 404


def test_a_referenced_user_cannot_be_deleted(
    client: TestClient,
    project_id: int,
) -> None:
    ada = client.post(
        "/api/v1/users",
        json={
            "display_name": "Ada",
            "password": TEST_PASSWORD,
            "email": "ada@example.com",
        },
    ).json()
    create_issue(client, project_id, assignee_id=ada["id"])

    response = client.delete(f"/api/v1/users/{ada['id']}")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "user.in_use"

    grace = client.post(
        "/api/v1/users",
        json={
            "display_name": "Grace",
            "password": TEST_PASSWORD,
            "email": "grace@example.com",
        },
    ).json()
    create_issue(client, project_id, title="Needs Grace", approver_id=grace["id"])
    refused = client.delete(f"/api/v1/users/{grace['id']}")
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "user.in_use"


def test_a_due_date_round_trips_over_json(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(
        client,
        project_id,
        due_at="2026-09-15T17:00:00",
    )
    assert issue["due_at"].startswith("2026-09-15T17:00:00")
    assert issue["created_at"]
    assert issue["updated_at"]

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"due_at": None},
    ).json()
    assert cleared["due_at"] is None


def test_a_start_date_round_trips_over_json(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(
        client,
        project_id,
        start_at="2026-09-14T09:00:00",
        due_at="2026-09-15T17:00:00",
    )
    assert issue["start_at"].startswith("2026-09-14T09:00:00")
    refused = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={
            "type": "story",
            "title": "Backwards",
            "start_at": "2026-09-16T09:00:00",
            "due_at": "2026-09-15T17:00:00",
        },
    )
    assert refused.status_code == 422
    assert refused.json()["detail"]["code"] == "issue.invalid"


def test_effort_round_trips_as_minutes(client: TestClient, project_id: int) -> None:
    issue = create_issue(client, project_id, estimate_minutes=90)
    assert issue["estimate_minutes"] == 90
    assert issue["remaining_minutes"] == 90
    assert issue["spent_minutes"] is None
    assert issue["story_points"] is None
    assert issue["business_value"] is None
    assert issue["impact"] is None
    assert issue["risk_assessment"] is None
    assert issue["approver_id"] is None
    assert issue["rollup"]["estimate_minutes"] == 90
    assert issue["rollup"]["descendants"] == 0

    listed = client.get(f"/api/v1/projects/{project_id}/issues").json()
    assert listed[0]["rollup"] is None

    updated = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"remaining_minutes": 30},
    ).json()
    assert updated["remaining_minutes"] == 30
    assert updated["estimate_minutes"] == 90

    cleared = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"estimate_minutes": None},
    ).json()
    assert cleared["estimate_minutes"] is None


def test_time_spent_round_trips_and_rolls_up_cancelled_work(
    client: TestClient,
    project_id: int,
) -> None:
    epic = create_issue(client, project_id, type="epic", title="Epic", spent_minutes=15)
    assert epic["spent_minutes"] == 15
    assert epic["estimate_minutes"] is None
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Dropped",
        parent_id=epic["id"],
        spent_minutes=45,
    )
    client.patch(f"/api/v1/issues/{story['id']}", json={"status": "cancelled"})
    kept = create_issue(
        client,
        project_id,
        type="story",
        title="Kept",
        parent_id=epic["id"],
    )

    updated = client.patch(
        f"/api/v1/issues/{kept['id']}",
        json={"spent_minutes": 30},
    ).json()
    assert updated["spent_minutes"] == 30

    cleared = client.patch(
        f"/api/v1/issues/{kept['id']}",
        json={"spent_minutes": None},
    ).json()
    assert cleared["spent_minutes"] is None

    refused = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={"type": "story", "title": "Negative", "spent_minutes": -1},
    )
    assert refused.status_code == 422

    body = client.get(f"/api/v1/issues/{epic['id']}").json()
    assert body["spent_minutes"] == 15
    assert body["rollup"]["spent_minutes"] == 60


def test_cost_round_trips_as_cents_and_rolls_up(
    client: TestClient,
    project_id: int,
) -> None:
    epic = create_issue(
        client,
        project_id,
        type="epic",
        title="Epic",
        planned_value_cents=10000,
    )
    assert epic["planned_value_cents"] == 10000
    assert epic["earned_value_cents"] is None
    assert epic["actual_cost_cents"] is None
    assert epic["rollup"]["budget_at_completion_cents"] == 10000
    assert epic["rollup"]["estimate_at_completion_cents"] is None

    create_issue(
        client,
        project_id,
        type="story",
        title="Story",
        parent_id=epic["id"],
        planned_value_cents=5000,
        earned_value_cents=5000,
        actual_cost_cents=2500,
    )
    body = client.get(f"/api/v1/issues/{epic['id']}").json()
    assert body["planned_value_cents"] == 10000
    assert body["rollup"]["planned_value_cents"] == 15000
    assert body["rollup"]["earned_value_cents"] == 5000
    assert body["rollup"]["actual_cost_cents"] == 2500
    assert body["rollup"]["budget_at_completion_cents"] == 15000
    assert body["rollup"]["schedule_performance_index"] == 0.3333

    cleared = client.patch(
        f"/api/v1/issues/{epic['id']}",
        json={"planned_value_cents": None},
    ).json()
    assert cleared["planned_value_cents"] is None
    assert cleared["rollup"]["planned_value_cents"] == 5000


def test_an_epic_reports_subtree_rollup(client: TestClient, project_id: int) -> None:
    epic = create_issue(
        client,
        project_id,
        type="epic",
        title="Epic",
        estimate_minutes=120,
    )
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Story",
        parent_id=epic["id"],
        estimate_minutes=60,
        remaining_minutes=30,
    )
    create_issue(
        client,
        project_id,
        type="subtask",
        title="Done",
        parent_id=story["id"],
        estimate_minutes=30,
        remaining_minutes=0,
    )
    subtask = client.get(f"/api/v1/issues/{story['id']}/children").json()[0]
    client.patch(f"/api/v1/issues/{subtask['id']}", json={"status": "done"})

    body = client.get(f"/api/v1/issues/{epic['id']}").json()
    assert body["estimate_minutes"] == 120
    assert body["rollup"] == {
        "estimate_minutes": 210,
        "remaining_minutes": 150,
        "spent_minutes": None,
        "descendants": 2,
        "descendants_done": 1,
        "descendants_cancelled": 0,
        "planned_value_cents": None,
        "earned_value_cents": None,
        "actual_cost_cents": None,
        "budget_at_completion_cents": None,
        "estimate_at_completion_cents": None,
        "schedule_performance_index": None,
        "cost_performance_index": None,
    }


def test_cancelled_children_are_counted_separately_in_api_rollup(
    client: TestClient,
    project_id: int,
) -> None:
    epic = create_issue(
        client,
        project_id,
        type="epic",
        title="Epic",
        estimate_minutes=120,
    )
    story = create_issue(
        client,
        project_id,
        type="story",
        title="Dropped",
        parent_id=epic["id"],
        estimate_minutes=60,
        remaining_minutes=45,
    )
    client.patch(f"/api/v1/issues/{story['id']}", json={"status": "cancelled"})

    body = client.get(f"/api/v1/issues/{epic['id']}").json()
    assert body["rollup"] == {
        "estimate_minutes": 180,
        "remaining_minutes": 120,
        "spent_minutes": None,
        "descendants": 1,
        "descendants_done": 0,
        "descendants_cancelled": 1,
        "planned_value_cents": None,
        "earned_value_cents": None,
        "actual_cost_cents": None,
        "budget_at_completion_cents": None,
        "estimate_at_completion_cents": None,
        "schedule_performance_index": None,
        "cost_performance_index": None,
    }


def test_created_at_cannot_be_patched(client: TestClient, project_id: int) -> None:
    issue = create_issue(client, project_id)
    response = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"created_at": "2020-01-01T00:00:00"},
    )
    assert response.status_code == 422


def test_labels_round_trip_and_filter(client: TestClient, project_id: int) -> None:
    tagged = create_issue(
        client,
        project_id,
        title="Tagged",
        labels=["Urgent", "bug"],
    )
    bare = create_issue(client, project_id, title="Bare")

    assert tagged["labels"] == ["bug", "urgent"]
    assert bare["labels"] == []
    catalog = client.get("/api/v1/labels").json()
    assert [item["name"] for item in catalog] == ["bug", "urgent"]

    by_label = client.get(
        f"/api/v1/projects/{project_id}/issues",
        params={"label": "URGENT"},
    ).json()
    unlabeled = client.get(
        f"/api/v1/projects/{project_id}/issues",
        params={"unlabeled": True},
    ).json()
    assert [issue["id"] for issue in by_label] == [tagged["id"]]
    assert [issue["id"] for issue in unlabeled] == [bare["id"]]

    cleared = client.patch(
        f"/api/v1/issues/{tagged['id']}",
        json={"labels": []},
    ).json()
    assert cleared["labels"] == []
    leftover = client.patch(
        f"/api/v1/issues/{bare['id']}",
        json={"title": "Still bare"},
    ).json()
    assert leftover["labels"] == []


def test_an_illegal_label_is_refused(client: TestClient, project_id: int) -> None:
    response = client.post(
        f"/api/v1/projects/{project_id}/issues",
        json={"type": "story", "title": "Nope", "labels": ["bad!"]},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "issue.invalid"


def test_priority_defaults_to_minor_and_round_trips(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id)
    assert issue["priority"] == "p4"

    created = create_issue(client, project_id, title="Blocker", priority="p1")
    assert created["priority"] == "p1"

    updated = client.patch(
        f"/api/v1/issues/{created['id']}",
        json={"priority": "p5"},
    ).json()
    assert updated["priority"] == "p5"
    assert updated["title"] == "Blocker"

    listed = client.get(
        f"/api/v1/projects/{project_id}/issues",
        params={"priority": "p5"},
    ).json()
    assert [item["id"] for item in listed] == [created["id"]]

    refused = client.patch(
        f"/api/v1/issues/{created['id']}",
        json={"priority": "p0"},
    )
    assert refused.status_code == 422


def test_a_completed_sprint_can_still_be_assigned(
    client: TestClient,
    project_id: int,
) -> None:
    past = client.post(
        f"/api/v1/projects/{project_id}/sprints",
        json={"name": "Past"},
    ).json()
    held = create_issue(client, project_id, title="Held", sprint_id=past["id"])
    client.patch(f"/api/v1/issues/{held['id']}", json={"status": "done"})
    assert client.post(f"/api/v1/sprints/{past['id']}/start").status_code == 200
    assert client.post(f"/api/v1/sprints/{past['id']}/complete").status_code == 200

    waiting = create_issue(client, project_id, title="Waiting")
    moved = client.patch(
        f"/api/v1/issues/{waiting['id']}",
        json={"sprint_id": past["id"]},
    )
    assert moved.status_code == 200
    assert moved.json()["sprint_id"] == past["id"]

    born = create_issue(client, project_id, title="Born late", sprint_id=past["id"])
    assert born["sprint_id"] == past["id"]

    still_held = client.get(f"/api/v1/issues/{held['id']}").json()
    assert still_held["sprint_id"] == past["id"]


def test_issue_history_lists_changes_oldest_first(
    client: TestClient,
    project_id: int,
) -> None:
    issue = create_issue(client, project_id, title="Before")
    renamed = client.patch(
        f"/api/v1/issues/{issue['id']}",
        json={"title": "After"},
    )
    assert renamed.status_code == 200

    response = client.get(f"/api/v1/issues/{issue['id']}/history")
    assert response.status_code == 200
    events = response.json()
    assert len(events) == 1
    assert events[0]["field"] == "title"
    assert events[0]["from_value"] == "Before"
    assert events[0]["to_value"] == "After"
    assert events[0]["actor_name"]


def test_missing_issue_history_is_not_found(client: TestClient) -> None:
    response = client.get("/api/v1/issues/999999/history")
    assert response.status_code == 404
