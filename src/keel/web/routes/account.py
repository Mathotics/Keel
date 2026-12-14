from typing import Annotated
from urllib.parse import quote, urlparse

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from keel.domain.enums import NotificationType
from keel.domain.errors import (
    DomainError,
    InvalidNotificationPreferenceError,
    NotFoundError,
)
from keel.paths import copyright_notice
from keel.services import auth as auth_service
from keel.services import notifications as notification_service
from keel.services import phone as phone_service
from keel.services import users as user_service
from keel.services.auth import SESSION_MAX_AGE, LoginRefused
from keel.services.identity import SESSION_COOKIE, TOKEN_FLASH_COOKIE
from keel.services.notifications import PreferenceChoice
from keel.version import package_version
from keel.web.context import ChromeDep, SessionDep, get_templates, page_context
from keel.web.csrf import attach_csrf_cookie, clear_csrf_cookie
from keel.web.paging import DEFAULT_PAGE_SIZE, PagerRequest, one_pager, page_rows
from keel.web.routes.reminders import profile_editor

router = APIRouter()
SEE_OTHER = 303


def _phone_context(session: Session, user_id: int) -> dict[str, str | None]:
    provider, url = phone_service.setup(session, user_id)
    return {
        "phone_delivery": phone_service.describe(provider, url),
        "phone_subscribe_url": url,
    }


def safe_next(value: str | None) -> str:
    """A same-site path. Anything else becomes the inbox."""
    if not value:
        return "/"
    candidate = value.strip()
    if (
        not candidate.startswith("/")
        or candidate.startswith("//")
        or candidate.startswith("/\\")
        or "\\" in candidate
    ):
        return "/"
    parsed = urlparse(candidate)
    if parsed.scheme or parsed.netloc:
        return "/"
    return candidate


def _secure(request: Request) -> bool:
    return request.url.scheme == "https"


def _client_host(request: Request) -> str:
    client = request.client
    if client is None:
        return ""
    return client.host


def _attach_session(response: RedirectResponse, token: str, request: Request) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_secure(request),
        path="/",
    )
    attach_csrf_cookie(response, request)


def _clear_session(response: RedirectResponse, request: Request) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        samesite="lax",
        httponly=True,
        secure=_secure(request),
    )
    clear_csrf_cookie(response, request)


@router.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    session: SessionDep,
    error: str | None = None,
    next: str | None = None,
    username: str = "",
) -> Response:
    current = request.cookies.get(SESSION_COOKIE)
    if current and auth_service.user_for_session(session, current) is not None:
        return RedirectResponse(safe_next(next), status_code=SEE_OTHER)
    return get_templates().TemplateResponse(
        request,
        "login.html",
        {
            "request": request,
            "version": package_version(),
            "copyright_notice": copyright_notice(),
            "error": error,
            "next": safe_next(next) if next else "",
            "username": username,
            "needs_password": not user_service.any_password_set(session),
        },
    )


@router.post("/login")
def login_submit(
    request: Request,
    session: SessionDep,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    next: Annotated[str, Form()] = "",
) -> RedirectResponse:
    destination = safe_next(next)
    try:
        user = auth_service.authenticate(
            session,
            username,
            password,
            client_host=_client_host(request),
        )
    except LoginRefused as exc:
        session.rollback()
        target = "/login?error=" + _query(exc.message)
        if username.strip():
            target += "&username=" + _query(username.strip())
        if destination != "/":
            target += "&next=" + _query(destination)
        return RedirectResponse(target, status_code=SEE_OTHER)
    token = auth_service.start_session(session, user)
    response = RedirectResponse(destination, status_code=SEE_OTHER)
    _attach_session(response, token, request)
    return response


@router.post("/logout")
def logout(request: Request, session: SessionDep) -> RedirectResponse:
    auth_service.revoke_session_token(
        session,
        request.cookies.get(SESSION_COOKIE, ""),
    )
    response = RedirectResponse("/login", status_code=SEE_OTHER)
    _clear_session(response, request)
    return response


@router.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request,
    session: SessionDep,
    chrome: ChromeDep,
    error: str | None = None,
    notice: str | None = None,
    page: int = 1,
    size: int = DEFAULT_PAGE_SIZE,
) -> HTMLResponse:
    user = chrome.current_user
    assert user is not None
    fresh = user_service.get_user(session, user.id)
    found = auth_service.list_tokens(session, fresh.id)
    pager = one_pager(
        "/profile",
        PagerRequest(
            label="Tokens per page",
            field_id="profile-token-size",
            aria_label="Token pages",
            empty="0 tokens",
            total=len(found),
            page=page,
            size=size,
        ),
    )
    new_token = request.cookies.get(TOKEN_FLASH_COOKIE)
    response = get_templates().TemplateResponse(
        request,
        "profile.html",
        page_context(
            request,
            chrome,
            profile=fresh,
            tokens=page_rows(found, pager.window),
            pager=pager,
            new_token=new_token,
            error=error,
            notice=notice,
            notification_preferences=notification_service.effective_preferences(
                session,
                fresh.id,
            ),
            reminder_form=profile_editor(session, fresh.id),
            **_phone_context(session, fresh.id),
        ),
    )
    if new_token:
        response.delete_cookie(
            TOKEN_FLASH_COOKIE,
            path="/profile",
            samesite="lax",
            httponly=True,
            secure=_secure(request),
        )
    return response


@router.post("/web/profile")
def update_profile(
    session: SessionDep,
    chrome: ChromeDep,
    display_name: Annotated[str, Form()],
    username: Annotated[str, Form()],
    first_name: Annotated[str, Form()] = "",
    last_name: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "",
    date_of_birth: Annotated[str, Form()] = "",
) -> RedirectResponse:
    user = chrome.current_user
    assert user is not None
    try:
        user_service.update_identity(
            session,
            user.id,
            display_name=display_name,
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            date_of_birth=user_service.parse_date_of_birth(date_of_birth),
        )
    except DomainError as exc:
        session.rollback()
        return _profile(exc.message)
    return _profile(notice="Profile updated.")


@router.post("/web/profile/notifications")
def update_notification_preferences(
    session: SessionDep,
    chrome: ChromeDep,
    notice_type: Annotated[list[str] | None, Form()] = None,
    email: Annotated[list[str] | None, Form()] = None,
    phone: Annotated[list[str] | None, Form()] = None,
    bell: Annotated[list[str] | None, Form()] = None,
) -> RedirectResponse:
    user = chrome.current_user
    assert user is not None
    try:
        choices = _posted_preferences(
            notice_type or [],
            email or [],
            phone or [],
            bell or [],
        )
        notification_service.replace_preferences(session, user.id, choices)
    except InvalidNotificationPreferenceError as exc:
        session.rollback()
        return _profile(exc.message)
    return _profile(notice="Notification preferences saved.")


def _posted_preferences(
    posted: list[str],
    emails: list[str],
    phones: list[str],
    bells: list[str],
) -> list[PreferenceChoice]:
    try:
        chosen = [NotificationType(item) for item in posted]
    except ValueError:
        raise InvalidNotificationPreferenceError(
            "Choose every notification type.",
        ) from None
    if chosen != list(NotificationType):
        raise InvalidNotificationPreferenceError("Choose every notification type.")
    return [
        PreferenceChoice(
            type=item,
            email=item.value in emails,
            phone=item.value in phones,
            bell=item.value in bells,
        )
        for item in NotificationType
    ]


@router.post("/web/profile/password")
def update_password(
    request: Request,
    session: SessionDep,
    chrome: ChromeDep,
    current_password: Annotated[str, Form()] = "",
    new_password: Annotated[str, Form()] = "",
    confirm_password: Annotated[str, Form()] = "",
) -> RedirectResponse:
    user = chrome.current_user
    assert user is not None
    fresh = user_service.get_user(session, user.id)
    try:
        token = auth_service.change_password(
            session,
            fresh,
            current_password,
            new_password,
            confirm_password,
            client_host=_client_host(request),
        )
    except LoginRefused as exc:
        session.rollback()
        return _profile(exc.message)
    except DomainError as exc:
        session.rollback()
        return _profile(exc.message)
    response = _profile(notice="Password updated.")
    _attach_session(response, token, request)
    return response


@router.post("/web/profile/tokens")
def create_profile_token(
    request: Request,
    session: SessionDep,
    chrome: ChromeDep,
    label: Annotated[str, Form()] = "",
) -> RedirectResponse:
    user = chrome.current_user
    assert user is not None
    fresh = user_service.get_user(session, user.id)
    try:
        issued = auth_service.create_token(session, fresh, label)
    except DomainError as exc:
        session.rollback()
        return _profile(exc.message)
    response = _profile(notice="Copy the new token now. It will not be shown again.")
    response.set_cookie(
        TOKEN_FLASH_COOKIE,
        issued.secret,
        max_age=120,
        httponly=True,
        samesite="lax",
        secure=_secure(request),
        path="/profile",
    )
    return response


@router.post("/web/profile/tokens/{token_id}/revoke")
def revoke_profile_token(
    session: SessionDep,
    chrome: ChromeDep,
    token_id: int,
) -> RedirectResponse:
    user = chrome.current_user
    assert user is not None
    try:
        auth_service.revoke_token(session, user.id, token_id)
    except NotFoundError as exc:
        session.rollback()
        return _profile(exc.message)
    except DomainError as exc:
        session.rollback()
        return _profile(exc.message)
    return _profile(notice="Token revoked.")


def _profile(error: str | None = None, notice: str | None = None) -> RedirectResponse:
    from keel.web.routes.forms import _back

    return _back("/profile", error, notice)


def _query(value: str) -> str:
    return quote(value, safe="")
