from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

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
    here = f"/projects/{project.key}/notes"
    if selected is not None:
        here = f"{here}?page={selected.id}"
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
            notes_here=here,
        ),
    )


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
