"""Comments on a note page. The page body stays unchanged."""

from collections.abc import Sequence

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from keel.db.models import NoteComment
from keel.domain.errors import InvalidCommentError, NotFoundError
from keel.services import notes as note_service
from keel.services import users as user_service


def get_comment(session: Session, comment_id: int) -> NoteComment:
    comment = session.get(NoteComment, comment_id)
    if comment is None:
        raise NotFoundError(f"No note comment with id {comment_id}.")
    return comment


def list_comments(
    session: Session,
    page_id: int,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[NoteComment]:
    from keel.services.paging import window

    note_service.get_page(session, page_id)
    return session.scalars(
        window(_comments_stmt(page_id), limit=limit, offset=offset),
    ).all()


def count_comments(session: Session, page_id: int) -> int:
    from keel.services.paging import count_rows

    note_service.get_page(session, page_id)
    return count_rows(session, _comments_stmt(page_id))


def _comments_stmt(page_id: int) -> Select[tuple[NoteComment]]:
    return (
        select(NoteComment)
        .where(NoteComment.page_id == page_id)
        .order_by(NoteComment.created_at, NoteComment.id)
    )


def create_comment(
    session: Session,
    page_id: int,
    body: str,
    author_id: int | None = None,
) -> NoteComment:
    page = note_service.get_page(session, page_id)
    if author_id is not None:
        user_service.get_user(session, author_id)
    comment = NoteComment(
        page_id=page.id,
        author_id=author_id,
        body=_clean_body(body),
    )
    session.add(comment)
    session.flush()
    return comment


def delete_comment(session: Session, comment_id: int) -> None:
    session.delete(get_comment(session, comment_id))
    session.flush()


def _clean_body(body: str) -> str:
    cleaned = body.strip()
    if not cleaned:
        raise InvalidCommentError("A comment needs a body.")
    return cleaned
