from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from keel.domain.access import Permission
from keel.domain.errors import DomainError
from keel.services import query as query_service
from keel.services.query import QueryResult
from keel.settings import KeelSettings
from keel.web.context import Chrome, ChromeDep, SessionDep, get_templates, page_context
from keel.web.forbid import require_page

router = APIRouter()


@router.get("/query", response_class=HTMLResponse)
def query_page(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
) -> HTMLResponse:
    denied = require_page(request, chrome, Permission.RUN_QUERY.value)
    if denied is not None:
        return denied
    return _render(request, chrome, session)


@router.post("/web/query", response_class=HTMLResponse)
def query_form(
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    sql: str = Form(""),
) -> HTMLResponse:
    denied = require_page(request, chrome, Permission.RUN_QUERY.value)
    if denied is not None:
        return denied
    settings = request.app.state.settings
    assert isinstance(settings, KeelSettings)
    error = ""
    result: QueryResult | None = None
    try:
        result = query_service.run_query(session, chrome.access, sql, settings)
    except DomainError as exc:
        error = exc.message
    return _render(request, chrome, session, sql=sql, result=result, error=error)


def _render(
    request: Request,
    chrome: Chrome,
    session: Session,
    *,
    sql: str = "",
    result: QueryResult | None = None,
    error: str = "",
) -> HTMLResponse:
    schema = query_service.visible_schema(session, chrome.access)
    return get_templates().TemplateResponse(
        request,
        "query.html",
        page_context(
            request,
            chrome,
            sql=sql,
            schema=schema,
            result=result,
            error=error,
        ),
    )
