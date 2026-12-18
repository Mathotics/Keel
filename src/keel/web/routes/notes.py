from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse

from keel.db.models import NotePage, NoteSection
from keel.domain.access import Permission
from keel.domain.errors import NotFoundError
from keel.services import access as access_service
from keel.services import note_comments as note_comment_service
from keel.services import notes as note_service
from keel.services import projects as project_service
from keel.services import users as user_service
from keel.web.context import Chrome, ChromeDep, SessionDep, get_templates, page_context
from keel.web.guards import require_project_key
from keel.web.note_folds import NOTES_FOLDED_COOKIE, encode_toggle, parse_folded
from keel.web.paging import (
    DEFAULT_PAGE_SIZE,
    PagerRequest,
    TablePager,
    page_rows,
    table_pagers,
)

router = APIRouter(prefix="/projects")


@router.get(
    "/{key}/notes",
    response_class=HTMLResponse,
    dependencies=[Depends(require_project_key(Permission.VIEW_NOTES))],
)
def notes_page(
    key: str,
    request: Request,
    chrome: ChromeDep,
    session: SessionDep,
    page: int | None = None,
    error: str | None = None,
    notice: str | None = None,
) -> HTMLResponse:
    project = project_service.get_project_by_key(session, key)
    tree = note_service.list_tree(session, project.id)
    selected = None
    if page is not None:
        try:
            selected = note_service.page_in_project(session, project, page)
        except NotFoundError:
            selected = None
    if selected is None:
        first = note_service.first_page_id(session, project.id)
        if first is not None:
            selected = note_service.get_page(session, first)
    folded = parse_folded(request.cookies.get(NOTES_FOLDED_COOKIE))
    path = f"/projects/{project.key}/notes"
    note_sections, sections_pager = _paged_notes(request, path, tree, selected)
    return get_templates().TemplateResponse(
        request,
        "notes.html",
        page_context(
            request,
            chrome,
            project=project,
            tree=tree,
            selected=selected,
            error=error,
            notice=notice,
            can_edit_notes=access_service.holds_project(
                session,
                chrome.access,
                project.id,
                Permission.EDIT_NOTES,
            ),
            can_comment=access_service.holds_project(
                session,
                chrome.access,
                project.id,
                Permission.COMMENT_NOTES,
            ),
            comments=_comment_views(session, chrome, project.id, selected),
            folded_notes=folded,
            notes_toggle=lambda key: encode_toggle(folded, key),
            notes_here=_here(request, path, selected),
            note_sections=note_sections,
            sections_pager=sections_pager,
            notes_default_size=DEFAULT_PAGE_SIZE,
            page_href=lambda page_id: _page_href(request, path, page_id),
        ),
    )


def _paged_notes(
    request: Request,
    path: str,
    tree: list[tuple[NoteSection, list[NotePage]]],
    selected: NotePage | None,
) -> tuple[list[tuple[NoteSection, list[NotePage], TablePager]], TablePager]:
    """The sections on this page, and each of those sections' pages."""
    keep = (("page", str(selected.id)),) if selected is not None else ()
    requests = [
        PagerRequest(
            label="Sections per page",
            field_id="note-sections-size",
            aria_label="Note sections",
            empty="0 sections",
            total=len(tree),
            page=_query_int(request, "sections_page", 1),
            size=_query_int(request, "sections_size", DEFAULT_PAGE_SIZE),
            key="sections",
            keep=keep,
        ),
        *(
            PagerRequest(
                label="Pages per page",
                field_id=f"note-section-{section.id}-size",
                aria_label=f"{section.title} pages",
                empty="0 pages",
                total=len(pages),
                page=_query_int(request, f"s{section.id}_page", 1),
                size=_query_int(request, f"s{section.id}_size", DEFAULT_PAGE_SIZE),
                key=f"s{section.id}",
                keep=keep,
            )
            for section, pages in tree
        ),
    ]
    pagers = table_pagers(path, requests)
    sections_pager = pagers[0]
    window = sections_pager.window
    visible = tree[window.offset : window.offset + window.page_size]
    section_pagers = pagers[1 + window.offset : 1 + window.offset + window.page_size]
    shown = [
        (section, list(page_rows(pages, pager.window)), pager)
        for (section, pages), pager in zip(visible, section_pagers, strict=True)
    ]
    return shown, sections_pager


def _here(request: Request, path: str, selected: NotePage | None) -> str:
    """Where a fold returns, keeping the open page and the list position."""
    pairs = _query_pairs(request)
    if selected is not None and not any(name == "page" for name, _value in pairs):
        pairs.append(("page", str(selected.id)))
    query = urlencode(pairs)
    return f"{path}?{query}" if query else path


def _page_href(request: Request, path: str, page_id: int) -> str:
    pairs = [(name, value) for name, value in _query_pairs(request) if name != "page"]
    pairs.append(("page", str(page_id)))
    return f"{path}?{urlencode(pairs)}"


def _query_pairs(request: Request) -> list[tuple[str, str]]:
    return [
        (name, value)
        for name, value in request.query_params.multi_items()
        if name not in {"error", "notice"} and value != ""
    ]


def _query_int(request: Request, name: str, default: int) -> int:
    """A query integer, or the default when the name is absent."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RequestValidationError(
            [
                {
                    "type": "int_parsing",
                    "loc": ("query", name),
                    "msg": "Input should be a valid integer",
                    "input": raw,
                }
            ]
        ) from exc


def _comment_views(
    session: SessionDep,
    chrome: Chrome,
    project_id: int,
    selected: object,
) -> list[dict[str, object]]:
    page_id = getattr(selected, "id", None)
    if not isinstance(page_id, int):
        return []
    comments = note_comment_service.list_comments(session, page_id)
    names = user_service.display_names(
        session,
        (comment.author_id for comment in comments),
    )
    can_delete_any = access_service.holds_project(
        session,
        chrome.access,
        project_id,
        Permission.DELETE_ANY_COMMENTS,
    )
    can_comment = access_service.holds_project(
        session,
        chrome.access,
        project_id,
        Permission.COMMENT_NOTES,
    )
    actor_id = chrome.access.user_id
    return [
        {
            "id": comment.id,
            "body": comment.body,
            "created_at": comment.created_at,
            "author_name": names.get(comment.author_id, "None")
            if comment.author_id is not None
            else "None",
            "can_delete": can_delete_any
            or (can_comment and comment.author_id == actor_id),
        }
        for comment in comments
    ]
