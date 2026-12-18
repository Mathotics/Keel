from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.integration.conftest import TEST_PASSWORD, _grant_password


def test_a_signed_in_form_carries_the_token_and_logout_accepts_it(
    client: TestClient,
) -> None:
    token = client.cookies.get("keel_csrf")
    assert token
    page = client.get("/")
    assert page.status_code == 200
    assert f'name="csrf_token" value="{token}"' in page.text
    assert 'src="/assets/js/csrf.js"' in page.text
    logged_out = client.post("/logout", follow_redirects=False)
    assert logged_out.status_code == 303
    assert logged_out.headers["location"] == "/login"


def test_logout_without_a_token_is_rejected(app: FastAPI) -> None:
    with TestClient(app) as raw:
        _grant_password(app, "Tester", TEST_PASSWORD)
        signed_in = raw.post(
            "/login",
            data={"username": "Tester", "password": TEST_PASSWORD},
            follow_redirects=False,
        )
        assert signed_in.status_code == 303
        denied = raw.post("/logout", follow_redirects=False)
        assert denied.status_code == 403
        token = raw.cookies.get("keel_csrf")
        assert token
        allowed = raw.post(
            "/logout",
            headers={"X-CSRF-Token": token, "Origin": "http://keel.test"},
            follow_redirects=False,
        )
        assert allowed.status_code == 303


def test_sign_in_accepts_a_leftover_session_cookie(app: FastAPI) -> None:
    with TestClient(app) as raw:
        _grant_password(app, "Tester", TEST_PASSWORD)
        raw.cookies.set("keel_session", "stale-session")
        page = raw.get("/login")
        assert page.status_code == 200
        token = raw.cookies.get("keel_csrf")
        assert token
        assert f'name="csrf_token" value="{token}"' in page.text
        signed = raw.post(
            "/login",
            data={
                "username": "Tester",
                "password": TEST_PASSWORD,
                "csrf_token": token,
            },
            headers={"Origin": "http://keel.test"},
            follow_redirects=False,
        )
        assert signed.status_code == 303
        assert signed.headers["location"] == "/"


def test_a_bad_token_is_rejected(client: TestClient) -> None:
    denied = client.post(
        "/logout",
        headers={"X-CSRF-Token": "not-the-token"},
        follow_redirects=False,
    )
    assert denied.status_code == 403
