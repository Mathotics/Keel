from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from keel.db.models import User
from keel.db.session import get_session
from keel.domain.access import Permission
from keel.domain.currency import DEFAULT_CURRENCY, SYMBOLS
from keel.domain.duration import format_minutes
from keel.domain.enums import INITIAL_PRIORITY, label
from keel.domain.money import format_money_display, format_money_edit, format_ratio
from keel.domain.schedule import format_clock
from keel.paths import copyright_notice, templates_dir
from keel.services import notifications as notification_service
from keel.services.access import Access, load_access
from keel.services.identity import (
    SESSION_COOKIE,
    bind_acting_user,
    resolve_current_user,
    user_for_request,
)
from keel.version import package_version
from keel.web.csrf import CSRF_COOKIE
from keel.web.markdown import render_markdown
from keel.web.nav import NAV_COOKIE, links_for, parse_order

__all__ = [
    "SESSION_COOKIE",
    "Chrome",
    "ChromeDep",
    "SessionDep",
    "get_chrome",
    "get_templates",
    "page_context",
    "public_context",
    "resolve_current_user",
]


@lru_cache
def get_templates() -> Jinja2Templates:
    templates = Jinja2Templates(directory=str(templates_dir()))
    templates.env.filters["label"] = label
    templates.env.filters["when"] = format_when
    templates.env.filters["datetime_local"] = datetime_local
    templates.env.filters["clock"] = format_clock
    templates.env.filters["day"] = format_day
    templates.env.filters["duration"] = format_duration
    templates.env.filters["money"] = format_money
    templates.env.filters["currency_symbol"] = currency_symbol
    templates.env.filters["ratio"] = format_ratio
    templates.env.filters["markdown"] = render_markdown
    return templates


def format_duration(value: int | None) -> str:
    """Shorthand effort for templates; unset stays blank."""
    if value is None:
        return ""
    return format_minutes(value)


def currency_symbol(code: str) -> str:
    """The symbol shown before an amount, or nothing when this code has none."""
    if not isinstance(code, str):
        return ""
    return SYMBOLS.get(code.strip().upper(), "")


def format_money(
    value: int | None,
    currency: str = DEFAULT_CURRENCY,
    style: str = "edit",
) -> str:
    """A cost amount for templates. Unset shows zero, not a blank."""
    amount = 0 if value is None else value
    code = currency if isinstance(currency, str) and currency else DEFAULT_CURRENCY
    if style == "display":
        return format_money_display(amount, code)
    return format_money_edit(amount, code)


def format_when(value: datetime | None) -> str:
    """UTC timestamps as they appear on issue pages."""
    if value is None:
        return "None"
    return _as_naive_utc(value).strftime("%Y-%m-%d %H:%M UTC")


def datetime_local(value: datetime | None) -> str:
    """Value for an HTML datetime-local input."""
    if value is None:
        return ""
    return _as_naive_utc(value).strftime("%Y-%m-%dT%H:%M")


def format_day(value: date | datetime | None) -> str:
    """Calendar dates as they appear on sprint pages."""
    if value is None:
        return "None"
    if isinstance(value, datetime):
        return _as_naive_utc(value).date().isoformat()
    return value.isoformat()


def _as_naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


@dataclass(frozen=True)
class Chrome:
    """What the shared bar and footer need on every page."""

    current_user: User | None
    access: Access
    unread: bool


def _current_user(request: Request, session: Session) -> User | None:
    return user_for_request(
        request.scope,
        session,
        authorization=request.headers.get("authorization"),
        session_cookie=request.cookies.get(SESSION_COOKIE),
    )


def get_request_session(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> Session:
    """Bind the signed-in user so history names a person."""
    bind_acting_user(_current_user(request, session))
    return session


def get_chrome(
    request: Request,
    session: Annotated[Session, Depends(get_request_session)],
) -> Chrome:
    current = _current_user(request, session)
    if current is not None and request.url.path == "/notifications":
        notification_service.mark_all_read(session, current.id)
    return Chrome(
        current_user=current,
        access=load_access(session, current.id if current is not None else None),
        unread=(
            notification_service.has_unread(session, current.id)
            if current is not None
            else False
        ),
    )


ChromeDep = Annotated[Chrome, Depends(get_chrome)]
SessionDep = Annotated[Session, Depends(get_request_session)]


def public_context(request: Request, **extra: Any) -> dict[str, Any]:
    """Version, copyright, and the CSRF token for a page outside the signed-in chrome.

    Sign-in and password recovery render with no chrome. A leftover session
    cookie still makes the cross-site check run, so the form has to carry the
    token that cookie's request was given.
    """
    return {
        "request": request,
        "version": package_version(),
        "copyright_notice": copyright_notice(),
        "csrf_token": request.cookies.get(CSRF_COOKIE, ""),
        **extra,
    }


def page_context(request: Request, chrome: Chrome, **extra: Any) -> dict[str, Any]:
    project = extra.get("project")
    key = getattr(project, "key", None)
    project_key = key if isinstance(key, str) else None
    nav_items = links_for(parse_order(request.cookies.get(NAV_COOKIE)), project_key)
    if not chrome.access.allows(Permission.RUN_QUERY.value):
        nav_items = [item for item in nav_items if item.key != "query"]
    context: dict[str, Any] = {
        "request": request,
        "version": package_version(),
        "copyright_notice": copyright_notice(),
        "current_user": chrome.current_user,
        "access": chrome.access,
        "unread_notices": chrome.unread,
        "nav_items": nav_items,
        "nav_keys": ",".join(item.key for item in nav_items),
        "csrf_token": request.cookies.get(CSRF_COOKIE, ""),
        **extra,
    }
    context.setdefault("find_query", "")
    context.setdefault("default_priority", INITIAL_PRIORITY)
    return context
