from collections.abc import Sequence

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from keel.db.models import Comment
from keel.domain.errors import InvalidCommentError, NotFoundError
from keel.services import issues as issue_service
from keel.services import users as user_service


def get_comment(session: Session, comment_id: int) -> Comment:
    comment = session.get(Comment, comment_id)
    if comment is None:
        raise NotFoundError(f"No comment with id {comment_id}.")
    return comment


def list_comments(
    session: Session,
    issue_id: int,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[Comment]:
    from keel.services.paging import window

    issue_service.get_issue(session, issue_id)
    return session.scalars(
        window(_comments_stmt(issue_id), limit=limit, offset=offset),
    ).all()


def count_comments(session: Session, issue_id: int) -> int:
    from keel.services.paging import count_rows

    issue_service.get_issue(session, issue_id)
    return count_rows(session, _comments_stmt(issue_id))


def _comments_stmt(issue_id: int) -> Select[tuple[Comment]]:
    return (
        select(Comment)
        .where(Comment.issue_id == issue_id)
        .order_by(Comment.created_at, Comment.id)
    )


def create_comment(
    session: Session,
    issue_id: int,
    body: str,
    author_id: int | None = None,
) -> Comment:
    issue = issue_service.get_issue(session, issue_id)
    if author_id is not None:
        user_service.get_user(session, author_id)
    comment = Comment(
        issue_id=issue.id,
        author_id=author_id,
        body=_clean_body(body),
    )
    session.add(comment)
    session.flush()
    from keel.services import notifications as notification_service
    from keel.services.identity import acting_user_id

    author = author_id if author_id is not None else acting_user_id()
    notification_service.record_comment(session, issue, comment.body, actor_id=author)
    return comment


def delete_comment(session: Session, comment_id: int) -> None:
    session.delete(get_comment(session, comment_id))
    session.flush()


def _clean_body(body: str) -> str:
    cleaned = body.strip()
    if not cleaned:
        raise InvalidCommentError("A comment needs a body.")
    return cleaned
