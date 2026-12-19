from typing import Any

from fastapi import APIRouter, Depends, Response, status

from keel.api.paging import PageDep, set_page_headers
from keel.api.v1.deps import ActingUserDep, SessionDep
from keel.api.v1.guards import (
    require_note_comment_delete,
    require_note_page,
    require_note_section,
    require_project,
)
from keel.domain.access import Permission
from keel.schemas.note import (
    NoteCommentCreate,
    NoteCommentRead,
    NotePageCreate,
    NotePageRead,
    NotePageUpdate,
    NoteSectionCreate,
    NoteSectionRead,
    NoteSectionUpdate,
    NoteTreeRead,
)
from keel.services import note_comments as note_comment_service
from keel.services import notes as note_service
from keel.services import users as user_service

router = APIRouter(tags=["notes"])


@router.get(
    "/projects/{project_id}/notes",
    response_model=NoteTreeRead,
    dependencies=[Depends(require_project(Permission.VIEW_NOTES))],
)
def read_notes(project_id: int, session: SessionDep) -> NoteTreeRead:
    return NoteTreeRead(
        project_id=project_id,
        sections=[
            NoteSectionRead.of(section, pages)
            for section, pages in note_service.list_tree(session, project_id)
        ],
    )


@router.post(
    "/projects/{project_id}/notes/sections",
    response_model=NoteSectionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_project(Permission.EDIT_NOTES))],
)
def create_section(
    project_id: int,
    payload: NoteSectionCreate,
    session: SessionDep,
) -> NoteSectionRead:
    section = note_service.create_section(session, project_id, payload.title)
    return NoteSectionRead.of(section, [])


@router.patch(
    "/notes/sections/{section_id}",
    response_model=NoteSectionRead,
    dependencies=[Depends(require_note_section(Permission.EDIT_NOTES))],
)
def update_section(
    section_id: int,
    payload: NoteSectionUpdate,
    session: SessionDep,
) -> NoteSectionRead:
    section = note_service.rename_section(session, section_id, payload.title)
    pages = [
        page
        for current, pages in note_service.list_tree(session, section.project_id)
        if current.id == section.id
        for page in pages
    ]
    return NoteSectionRead.of(section, pages)


@router.delete(
    "/notes/sections/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_note_section(Permission.EDIT_NOTES))],
)
def delete_section(section_id: int, session: SessionDep) -> Response:
    note_service.delete_section(session, section_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/notes/sections/{section_id}/pages",
    response_model=NotePageRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_note_section(Permission.EDIT_NOTES))],
)
def create_page(
    section_id: int,
    payload: NotePageCreate,
    session: SessionDep,
) -> NotePageRead:
    page = note_service.create_page(
        session,
        section_id,
        payload.title,
        payload.body,
    )
    return NotePageRead.of(page)


@router.get(
    "/notes/pages/{page_id}",
    response_model=NotePageRead,
    dependencies=[Depends(require_note_page(Permission.VIEW_NOTES))],
)
def read_page(page_id: int, session: SessionDep) -> NotePageRead:
    return NotePageRead.of(note_service.get_page(session, page_id))


@router.patch(
    "/notes/pages/{page_id}",
    response_model=NotePageRead,
    dependencies=[Depends(require_note_page(Permission.EDIT_NOTES))],
)
def update_page(
    page_id: int,
    payload: NotePageUpdate,
    session: SessionDep,
) -> NotePageRead:
    page = note_service.update_page(
        session,
        page_id,
        title=payload.title if "title" in payload.model_fields_set else None,
        body=payload.body if "body" in payload.model_fields_set else None,
    )
    return NotePageRead.of(page)


@router.delete(
    "/notes/pages/{page_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_note_page(Permission.EDIT_NOTES))],
)
def delete_page(page_id: int, session: SessionDep) -> Response:
    note_service.delete_page(session, page_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _comment_reads(
    session: SessionDep,
    comments: list[Any],
) -> list[NoteCommentRead]:
    names = user_service.display_names(
        session,
        (comment.author_id for comment in comments),
    )
    return [
        NoteCommentRead.of(
            comment,
            names.get(comment.author_id, "None")
            if comment.author_id is not None
            else "None",
        )
        for comment in comments
    ]


@router.get(
    "/notes/pages/{page_id}/comments",
    response_model=list[NoteCommentRead],
    dependencies=[Depends(require_note_page(Permission.VIEW_NOTES))],
)
def list_page_comments(
    page_id: int,
    session: SessionDep,
    response: Response,
    page: PageDep,
) -> list[NoteCommentRead]:
    set_page_headers(
        response,
        total=note_comment_service.count_comments(session, page_id),
        page=page,
    )
    return _comment_reads(
        session,
        list(
            note_comment_service.list_comments(
                session,
                page_id,
                limit=page.limit,
                offset=page.offset,
            ),
        ),
    )


@router.post(
    "/notes/pages/{page_id}/comments",
    response_model=NoteCommentRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_note_page(Permission.COMMENT_NOTES))],
)
def create_page_comment(
    page_id: int,
    payload: NoteCommentCreate,
    session: SessionDep,
    acting_user: ActingUserDep,
) -> NoteCommentRead:
    comment = note_comment_service.create_comment(
        session,
        page_id,
        payload.body,
        author_id=None if acting_user is None else acting_user.id,
    )
    author_name = "None"
    if comment.author_id is not None and acting_user is not None:
        author_name = acting_user.display_name
    return NoteCommentRead.of(comment, author_name)


@router.delete(
    "/notes/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_note_comment_delete)],
)
def delete_page_comment(comment_id: int, session: SessionDep) -> None:
    note_comment_service.delete_comment(session, comment_id)
