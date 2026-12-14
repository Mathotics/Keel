from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.responses import PlainTextResponse

from keel.settings import KeelSettings
from keel.web.csrf import CsrfMiddleware, normalize_origin, tokens_match


def _app(public_url: str = "http://keel.test") -> FastAPI:
    application = FastAPI()
    application.state.settings = KeelSettings(_env_file=None, public_url=public_url)

    @application.post("/web/touch")
    def touch() -> PlainTextResponse:
        return PlainTextResponse("ok")

    @application.get("/page")
    def page(request: Request) -> PlainTextResponse:
        return PlainTextResponse(request.cookies.get("keel_csrf", ""))

    application.add_middleware(CsrfMiddleware)
    return application


def test_tokens_match_rejects_a_different_length() -> None:
    assert tokens_match("abc", "abcd") is False
    assert tokens_match("abc", "abc") is True
    assert tokens_match("", "abc") is False


def test_normalize_origin_fills_the_default_port() -> None:
    assert normalize_origin("http://Keel.Test/page") == "http://keel.test:80"
    assert normalize_origin("https://keel.test:8443") == "https://keel.test:8443"
    assert normalize_origin("null") is None


def _client(public_url: str = "http://keel.test", **cookies: str) -> TestClient:
    client = TestClient(_app(public_url))
    for name, value in cookies.items():
        client.cookies.set(name, value)
    return client


def test_a_cookie_post_without_a_token_is_rejected() -> None:
    response = _client(keel_session="session").post(
        "/web/touch",
        headers={"Origin": "http://keel.test"},
    )
    assert response.status_code == 403
    assert "Cross-site request blocked." in response.text


def test_a_cross_origin_cookie_post_is_rejected() -> None:
    response = _client(keel_session="session", keel_csrf="token").post(
        "/web/touch",
        headers={"Origin": "http://other.test", "X-CSRF-Token": "token"},
    )
    assert response.status_code == 403


def test_a_matching_header_from_this_server_is_accepted() -> None:
    response = _client(keel_session="session", keel_csrf="token").post(
        "/web/touch",
        headers={"Referer": "http://keel.test/home", "X-CSRF-Token": "token"},
    )
    assert response.status_code == 200
    assert response.text == "ok"


def test_a_matching_form_field_is_accepted() -> None:
    response = _client(keel_session="session", keel_csrf="token").post(
        "/web/touch",
        data={"csrf_token": "token", "name": "Ada"},
        headers={"Origin": "http://keel.test"},
    )
    assert response.status_code == 200


def test_a_bearer_call_skips_the_cookie_check() -> None:
    response = _client(keel_session="session").post(
        "/web/touch",
        headers={"Authorization": "Bearer secret"},
    )
    assert response.status_code == 200


def test_an_anonymous_post_is_not_checked() -> None:
    response = _client().post(
        "/web/touch",
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 200


def test_a_safe_request_issues_a_token_for_the_session() -> None:
    response = _client(keel_session="session").get("/page")
    issued = response.text
    assert issued
    assert response.cookies["keel_csrf"] == issued


def test_without_a_public_url_another_port_is_still_rejected() -> None:
    client = _client("", keel_session="session", keel_csrf="token")
    response = client.post(
        "/web/touch",
        headers={"Origin": "http://testserver:9999", "X-CSRF-Token": "token"},
    )
    assert response.status_code == 403
    allowed = client.post(
        "/web/touch",
        headers={"Origin": "http://testserver", "X-CSRF-Token": "token"},
    )
    assert allowed.status_code == 200
