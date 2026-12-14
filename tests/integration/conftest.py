from collections.abc import Iterator
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TEST_PASSWORD = "tester-password"
_UNSAFE = {"post", "put", "patch", "delete"}


class KeelClient(TestClient):
    """Sends the session CSRF token the browser would send after a page load."""

    def request(  # type: ignore[override]
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> Any:
        if method.lower() in _UNSAFE:
            headers = dict(kwargs.get("headers") or {})
            present = {_header_name(key) for key in headers}
            token = self.cookies.get("keel_csrf")
            if token and "x-csrf-token" not in present:
                headers["X-CSRF-Token"] = token
            if token and "origin" not in present:
                headers["Origin"] = _origin(cast(FastAPI, self.app))
            kwargs["headers"] = headers
        return super().request(method, url, **kwargs)


def _header_name(key: object) -> str:
    if isinstance(key, bytes):
        return key.decode().lower()
    return str(key).lower()


def _origin(app: FastAPI) -> str:
    settings = getattr(app.state, "settings", None)
    public = ""
    if settings is not None:
        public = settings.configured_public_url()
    return public or "http://testserver"


@pytest.fixture
def client(app: FastAPI) -> Iterator[KeelClient]:
    """A signed-in client. The lifespan seeds Tester; this fixture sets a password."""
    with KeelClient(app) as client:
        _grant_password(app, "Tester", TEST_PASSWORD)
        signed_in = client.post(
            "/login",
            data={"username": "Tester", "password": TEST_PASSWORD},
            follow_redirects=False,
        )
        assert signed_in.status_code == 303, signed_in.text
        yield client


@pytest.fixture
def anonymous_client(app: FastAPI) -> Iterator[KeelClient]:
    """The seeded user has a password, and the client has not signed in."""
    with KeelClient(app) as client:
        _grant_password(app, "Tester", TEST_PASSWORD)
        yield client


def _grant_password(app: FastAPI, username: str, password: str) -> None:
    from keel.services import users as user_service

    with app.state.session_factory() as session:
        user = user_service.find_by_username(session, username)
        assert user is not None
        user_service.set_password(session, user, password)
        session.commit()
