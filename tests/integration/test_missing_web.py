from fastapi.testclient import TestClient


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
