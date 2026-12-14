from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from keel.db.models import Issue
from keel.domain.enums import CLOSED_STATUSES
from keel.services import dependencies as dependency_service
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services.issues import IssueFilters


@dataclass(frozen=True)
class BacklogItem:
    issue: Issue
    unresolved_blockers: int


def project_backlog(
    session: Session,
    project_id: int,
    *,
    filters: IssueFilters | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[BacklogItem]:
    """Unscheduled issues that are not closed, oldest first."""
    from keel.services.paging import window

    project_service.get_project(session, project_id)
    issues = session.scalars(
        window(_backlog_stmt(project_id, filters), limit=limit, offset=offset),
    ).all()
    counts = dependency_service.unresolved_blocker_counts(
        session,
        [issue.id for issue in issues],
    )
    return tuple(
        BacklogItem(issue=issue, unresolved_blockers=counts.get(issue.id, 0))
        for issue in issues
    )


def count_backlog(
    session: Session,
    project_id: int,
    *,
    filters: IssueFilters | None = None,
) -> int:
    from keel.services.paging import count_rows

    project_service.get_project(session, project_id)
    return count_rows(session, _backlog_stmt(project_id, filters))


def _backlog_stmt(
    project_id: int,
    filters: IssueFilters | None = None,
) -> Select[tuple[Issue]]:
    statement = (
        select(Issue)
        .where(
            Issue.project_id == project_id,
            Issue.sprint_id.is_(None),
            Issue.status.notin_(CLOSED_STATUSES),
        )
        .order_by(Issue.created_at, Issue.id)
    )
    if filters is None:
        return statement
    return issue_service.restrict(statement, filters)
