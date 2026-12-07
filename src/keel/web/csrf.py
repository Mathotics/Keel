"""Reject cross-site cookie submissions.

A session cookie on an unsafe method must bring a matching token and an
Origin or Referer for this server. A bearer token is an API call and skips
the check. Anonymous posts, such as signing in, have no session cookie yet.
"""

import secrets
from urllib.parse import parse_qs, urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from keel.services.auth import SESSION_MAX_AGE
from keel.services.identity import SESSION_COOKIE
from keel.settings import KeelSettings

CSRF_COOKIE = "keel_csrf"
CSRF_HEADER = "x-csrf-token"
CSRF_FIELD = "csrf_token"
_UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_BLOCKED = "Cross-site request blocked."


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def tokens_match(expected: str, submitted: str) -> bool:
    if not expected or not submitted or len(expected) != len(submitted):
        return False
    return secrets.compare_digest(expected, submitted)


def normalize_origin(value: str) -> str | None:
    """scheme://host:port, with the default port filled in. Invalid stays empty."""
    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    port = parsed.port
    if port is None:
        port = 443 if parsed.scheme == "https" else 80
    return f"{parsed.scheme}://{parsed.hostname.lower()}:{port}"


def allowed_origin(request: Request) -> str | None:
    """The origin a cookie submission must name.

    The configured public URL wins. Without one, the request's own origin is
    the only match, so another port on this host still fails.
    """
    settings = getattr(request.app.state, "settings", None)
    configured = ""
    if isinstance(settings, KeelSettings):
        configured = settings.configured_public_url()
    if configured:
        return normalize_origin(configured)
    return normalize_origin(str(request.base_url))


def submission_origin(request: Request) -> str | None:
    origin = request.headers.get("origin")
    if origin:
        return normalize_origin(origin)
    referer = request.headers.get("referer")
    if referer:
        return normalize_origin(referer)
    return None


def origin_allowed(request: Request) -> bool:
    submitted = submission_origin(request)
    allowed = allowed_origin(request)
    return submitted is not None and submitted == allowed


def token_from_body(content_type: str, body: bytes) -> str:
    mime = content_type.split(";", 1)[0].strip().lower()
    if mime != "application/x-www-form-urlencoded" or not body:
        return ""
    parsed = parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True)
    values = parsed.get(CSRF_FIELD) or []
    return values[0] if values else ""


def attach_csrf_cookie(response: Response, request: Request) -> None:
    secure = request.url.scheme == "https"
    response.set_cookie(
        CSRF_COOKIE,
        new_csrf_token(),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def clear_csrf_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        CSRF_COOKIE,
        path="/",
        samesite="lax",
        httponly=True,
        secure=request.url.scheme == "https",
    )


class CsrfMiddleware:
    """Origin check plus a double-submit token for cookie sessions."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        if not request.cookies.get(SESSION_COOKIE):
            await self.app(scope, receive, send)
            return
        if request.method.upper() not in _UNSAFE:
            issued = _issue_missing_token(scope, request)
            await self.app(scope, receive, _sending(send, issued, request))
            return
        if _bearer(request):
            await self.app(scope, receive, send)
            return
        if not origin_allowed(request):
            await _reject(scope, receive, send)
            return
        header_token = request.headers.get(CSRF_HEADER, "")
        expected = request.cookies.get(CSRF_COOKIE, "")
        if header_token:
            if not tokens_match(expected, header_token):
                await _reject(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return
        body = await _read_body(receive)
        submitted = token_from_body(request.headers.get("content-type", ""), body)
        if not tokens_match(expected, submitted):
            await _reject(scope, receive, send)
            return
        await self.app(scope, _replay(body), send)


def _bearer(request: Request) -> bool:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return scheme.lower() == "bearer" and bool(token.strip())


def _issue_missing_token(scope: Scope, request: Request) -> str | None:
    if request.cookies.get(CSRF_COOKIE):
        return None
    token = new_csrf_token()
    _inject_cookie(scope, CSRF_COOKIE, token)
    return token


def _inject_cookie(scope: Scope, name: str, value: str) -> None:
    headers = list(scope.get("headers") or [])
    addition = f"{name}={value}".encode()
    for index, (key, raw) in enumerate(headers):
        if key.lower() == b"cookie":
            headers[index] = (key, raw + b"; " + addition)
            scope["headers"] = headers
            return
    headers.append((b"cookie", addition))
    scope["headers"] = headers


def _sending(send: Send, token: str | None, request: Request) -> Send:
    if token is None:
        return send

    cookie = _set_cookie_bytes(token, request.url.scheme == "https")

    async def send_with_cookie(message: Message) -> None:
        if message["type"] == "http.response.start":
            headers = MutableHeaders(raw=list(message.get("headers") or []))
            headers.append("set-cookie", cookie.decode())
            message = {**message, "headers": headers.raw}
        await send(message)

    return send_with_cookie


def _set_cookie_bytes(token: str, secure: bool) -> bytes:
    response = Response()
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
    for key, value in response.raw_headers:
        if key.lower() == b"set-cookie":
            return value
    return b""


def _replay(body: bytes) -> Receive:
    sent = False

    async def receive() -> Message:
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return receive


async def _read_body(receive: Receive) -> bytes:
    chunks: list[bytes] = []
    while True:
        message = await receive()
        if message["type"] != "http.request":
            break
        chunks.append(message.get("body", b""))
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


async def _reject(scope: Scope, receive: Receive, send: Send) -> None:
    headers = Headers(scope=scope)
    path = scope.get("path") or ""
    wants_json = (
        isinstance(path, str)
        and path.startswith("/api/")
        or "application/json" in headers.get("accept", "")
        or "application/json" in headers.get("content-type", "")
    )
    if wants_json:
        response: Response = JSONResponse({"detail": _BLOCKED}, status_code=403)
    else:
        response = HTMLResponse(f"<p>{_BLOCKED}</p>", status_code=403)
    await response(scope, receive, send)
