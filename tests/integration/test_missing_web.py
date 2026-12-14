from fastapi.testclient import TestClient

from tests.integration.test_issues_api import create_issue


def test_an_unknown_address_is_a_page(client: TestClient) -> None:
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert "text/html" in response.headers["content-type"]
    assert "<h1>Not found</h1>" in response.text
    assert "That page could not be found." in response.text


def test_a_missing_api_record_stays_json(client: TestClient) -> None:
    response = client.get("/api/v1/issues/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "No issue with id 999999."


def test_the_backlog_filter_hides_other_statuses(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"key": "KEEL", "name": "Keel"},
    ).json()
    create_issue(client, project["id"], title="Waiting")
    create_issue(client, project["id"], title="Started", status="in_progress")

    page = client.get("/projects/KEEL/backlog")
    assert "keel-filters" in page.text
    assert "Waiting" in page.text
    assert "Started" in page.text

    narrowed = client.get("/projects/KEEL/backlog?status=in_progress")
    assert "Started" in narrowed.text
    assert "Waiting" not in narrowed.text
