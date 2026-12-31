from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from keel.domain.errors import DomainError, NotFoundError
from keel.services import widgets as widget_service
from keel.settings import KeelSettings
from keel.web.context import ChromeDep, SessionDep
from keel.web.routes.forms import _back
from keel.web.routes.pages import _load_home, render_home

router = APIRouter(prefix="/web")


@router.post("/widgets")
def create_widget(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    title: Annotated[str, Form()] = "",
    sql: Annotated[str, Form()] = "",
    widget_type: Annotated[str, Form()] = "sql_table",
    row_limit: Annotated[str, Form()] = "",
    refresh_seconds: Annotated[str, Form()] = "0",
    width: Annotated[str, Form()] = "1",
    height: Annotated[str, Form()] = "1",
) -> RedirectResponse:
    try:
        widget_service.create_widget(
            session,
            chrome.access,
            _settings(request),
            widget_type=widget_type,
            title=title,
            sql=sql,
            row_limit=_optional_int(row_limit),
            refresh_seconds=_int(refresh_seconds, 0),
            layout={"width": _int(width, 1), "height": _int(height, 1)},
        )
    except (DomainError, NotFoundError, ValueError) as exc:
        return _back(_home_form("new"), error=_message(exc))
    return _back("/")


@router.post("/widgets/preview", response_class=HTMLResponse)
def preview_widget(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    title: Annotated[str, Form()] = "",
    sql: Annotated[str, Form()] = "",
    row_limit: Annotated[str, Form()] = "",
    refresh_seconds: Annotated[str, Form()] = "0",
    widget_id: Annotated[str, Form()] = "",
    widget_type: Annotated[str, Form()] = "sql_table",
    width: Annotated[str, Form()] = "1",
    height: Annotated[str, Form()] = "1",
) -> HTMLResponse:
    loaded = _load_home(request, chrome, session)
    preview: dict[str, object] = {
        "id": widget_id,
        "title": title,
        "sql": sql,
        "row_limit": row_limit,
        "refresh_seconds": _int(refresh_seconds, 0),
        "width": _int(width, 1),
        "height": _int(height, 1),
        "widget_type": widget_type,
        "inbox": False,
        "missing_inbox": [],
        "can_add_sql": True,
    }
    try:
        limit = _optional_int(row_limit)
    except ValueError:
        preview["row_limit"] = row_limit
    else:
        preview["row_limit"] = "" if limit is None else limit
    return render_home(
        request,
        chrome,
        session,
        inbox=loaded["inbox"],  # type: ignore[arg-type]
        has_projects=bool(loaded["has_projects"]),
        collapsed=loaded["collapsed"],
        inbox_toggle=loaded["inbox_toggle"],
        preview=preview,
    )


@router.post("/widgets/order")
def reorder_widgets(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    order: Annotated[str, Form()] = "",
) -> RedirectResponse:
    ids = [int(part) for part in order.split(",") if part.strip().isdigit()]
    try:
        widget_service.reorder_widgets(
            session,
            _user_id(chrome),
            ids,
            _settings(request),
        )
    except (DomainError, NotFoundError) as exc:
        return _back("/", error=_message(exc))
    return _back("/")


@router.post("/widgets/{widget_id}")
def update_widget(
    widget_id: int,
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    title: Annotated[str, Form()] = "",
    sql: Annotated[str, Form()] = "",
    row_limit: Annotated[str, Form()] = "",
    refresh_seconds: Annotated[str, Form()] = "0",
    width: Annotated[str, Form()] = "1",
    height: Annotated[str, Form()] = "1",
) -> RedirectResponse:
    try:
        widget_service.update_widget(
            session,
            chrome.access,
            _settings(request),
            widget_id,
            title=title,
            sql=sql or None,
            row_limit=_optional_int(row_limit),
            refresh_seconds=_int(refresh_seconds, 0),
            layout={"width": _int(width, 1), "height": _int(height, 1)},
        )
    except (DomainError, NotFoundError, ValueError) as exc:
        return _back(_home_form(str(widget_id)), error=_message(exc))
    return _back("/")


@router.post("/widgets/{widget_id}/delete")
def delete_widget(
    widget_id: int,
    chrome: ChromeDep,
    session: SessionDep,
) -> RedirectResponse:
    try:
        widget_service.delete_widget(session, _user_id(chrome), widget_id)
    except NotFoundError as exc:
        return _back("/", error=exc.message)
    return _back("/")


@router.post("/widgets/{widget_id}/move")
def move_widget(
    widget_id: int,
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    direction: Annotated[str, Form()] = "",
) -> RedirectResponse:
    try:
        widget_service.move_widget(
            session,
            _user_id(chrome),
            widget_id,
            direction,
            _settings(request),
        )
    except (DomainError, NotFoundError) as exc:
        return _back("/", error=_message(exc))
    return _back("/")


@router.post("/widgets/{widget_id}/resize")
def resize_widget(
    widget_id: int,
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    width: Annotated[str, Form()] = "",
    height: Annotated[str, Form()] = "",
) -> RedirectResponse:
    try:
        widget_service.resize_widget(
            session,
            chrome.access,
            _settings(request),
            widget_id,
            width=_optional_int(width),
            height=_optional_int(height),
        )
    except (DomainError, NotFoundError, ValueError) as exc:
        return _back("/", error=_message(exc))
    return _back("/")


def _settings(request: Request) -> KeelSettings:
    settings = request.app.state.settings
    assert isinstance(settings, KeelSettings)
    return settings


def _user_id(chrome: ChromeDep) -> int:
    user = chrome.current_user
    if user is None:
        raise NotFoundError("No widget.")
    return user.id


def _optional_int(raw: str) -> int | None:
    cleaned = raw.strip()
    if not cleaned:
        return None
    return int(cleaned)


def _int(raw: str, default: int) -> int:
    cleaned = raw.strip()
    if not cleaned:
        return default
    return int(cleaned)


def _home_form(widget: str) -> str:
    return "/?widget=" + widget


def _message(exc: Exception) -> str:
    if isinstance(exc, ValueError):
        return "The widget could not be saved."
    message = getattr(exc, "message", None)
    if isinstance(message, str) and message:
        return message
    return "The widget could not be saved."
