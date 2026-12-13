from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from keel.domain.errors import DomainError, NotFoundError, PermissionDeniedError

_JSON_PAGES = frozenset({"/openapi.json", "/docs", "/redoc"})


def _html_page(request: Request) -> bool:
    """Browser pages explain a miss. The JSON API keeps its error body."""
    path = request.url.path
    return not path.startswith("/api/") and path not in _JSON_PAGES


def register_error_handlers(application: FastAPI) -> None:
    async def domain_error(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, DomainError)
        if isinstance(exc, PermissionDeniedError) and not request.url.path.startswith(
            "/api/"
        ):
            from keel.web.forbid import forbidden_response

            return await run_in_threadpool(forbidden_response, request)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.as_detail()},
        )

    async def not_found(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, NotFoundError)
        if _html_page(request):
            from keel.web.forbid import missing_response

            return await run_in_threadpool(missing_response, request, exc.message)
        return JSONResponse(status_code=404, content={"detail": exc.message})

    async def http_error(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, StarletteHTTPException)
        if exc.status_code == 404 and _html_page(request):
            from keel.web.forbid import missing_response

            detail = exc.detail if isinstance(exc.detail, str) else ""
            message = (
                "That page could not be found."
                if detail in {"", "Not Found"}
                else detail
            )
            return await run_in_threadpool(missing_response, request, message)
        return await http_exception_handler(request, exc)

    application.add_exception_handler(DomainError, domain_error)
    application.add_exception_handler(NotFoundError, not_found)
    application.add_exception_handler(StarletteHTTPException, http_error)
