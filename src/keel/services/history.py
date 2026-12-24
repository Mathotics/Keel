from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import Select, func, select, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from keel.db.models import Issue, IssueHistory, Project, Sprint, User
from keel.domain.currency import DEFAULT_CURRENCY
from keel.domain.duration import format_minutes
from keel.domain.enums import (
    IssueImpact,
    IssuePriority,
    IssueRiskAssessment,
    IssueStatus,
    IssueType,
    label,
)
from keel.domain.money import format_money_edit
from keel.services.identity import acting_display_name

SYSTEM_ACTOR = "Keel"

FIELD_STATUS = "status"
FIELD_ASSIGNEE = "assignee"
FIELD_APPROVER = "approver"
FIELD_SPRINT = "sprint"
FIELD_ESTIMATE = "estimate"
FIELD_REMAINING = "remaining"
FIELD_SPENT = "time spent"
FIELD_POINTS = "story points"
FIELD_BUSINESS_VALUE = "business value"
FIELD_PLANNED_VALUE = "planned value"
FIELD_EARNED_VALUE = "earned value"
FIELD_ACTUAL_COST = "actual cost"
FIELD_DUE = "due date"
FIELD_PARENT = "parent"
FIELD_TYPE = "type"
FIELD_PRIORITY = "priority"
FIELD_IMPACT = "impact"
FIELD_RISK_ASSESSMENT = "risk assessment"
FIELD_TITLE = "title"
FIELD_DESCRIPTION = "description"
FIELD_DEFINITION_OF_DONE = "definition of done"
FIELD_LOCATION = "location"
FIELD_TARGET_RELEASE = "target release"
FIELD_LABELS = "labels"

UNASSIGNED = "Unassigned"
UNSCHEDULED = "Unscheduled"
NO_PARENT = "No parent"
NONE = "none"


def current_actor_name() -> str:
    return acting_display_name() or SYSTEM_ACTOR


def list_history(
    session: Session,
    issue_id: int,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[IssueHistory]:
    from keel.services.paging import window

    _require_issue(session, issue_id)
    return session.scalars(
        window(_history_stmt(issue_id), limit=limit, offset=offset),
    ).all()


def count_history(session: Session, issue_id: int) -> int:
    from keel.services.paging import count_rows

    _require_issue(session, issue_id)
    return count_rows(session, _history_stmt(issue_id))


def page_completion_times(
    session: Session,
    project_id: int,
    *,
    limit: int,
    offset: int,
) -> tuple[list[tuple[int, datetime]], int]:
    """One page of Done issues, oldest id first, and how many Done issues exist."""
    done = select(Issue).where(
        Issue.project_id == project_id,
        Issue.status == IssueStatus.DONE,
    )
    total = int(session.scalar(select(func.count()).select_from(done.subquery())) or 0)
    issues = session.scalars(done.order_by(Issue.id).offset(offset).limit(limit)).all()
    times = completion_times(session, issues)
    return [
        (issue.id, times.get(issue.id, issue.created_at)) for issue in issues
    ], total


def _require_issue(session: Session, issue_id: int) -> None:
    from keel.services import issues as issue_service

    issue_service.get_issue(session, issue_id)


def _history_stmt(issue_id: int) -> Select[tuple[IssueHistory]]:
    return (
        select(IssueHistory)
        .where(IssueHistory.issue_id == issue_id)
        .order_by(IssueHistory.created_at, IssueHistory.id)
    )


def record(
    session: Session,
    issue_id: int,
    *,
    field: str,
    from_value: str,
    to_value: str,
    actor_name: str | None = None,
) -> IssueHistory | None:
    """Append one line when the snapshotted labels differ."""
    if from_value == to_value:
        return None
    event = IssueHistory(
        issue_id=issue_id,
        actor_name=actor_name if actor_name is not None else current_actor_name(),
        field=field,
        from_value=from_value,
        to_value=to_value,
    )
    session.add(event)
    session.flush()
    return event


def completion_times(session: Session, issues: Sequence[Issue]) -> dict[int, datetime]:
    """Latest move to Done, or created_at when an issue was born Done."""
    done = [issue for issue in issues if issue.status is IssueStatus.DONE]
    if not done:
        return {}
    ids = [issue.id for issue in done]
    rows = session.scalars(
        select(IssueHistory)
        .where(
            IssueHistory.issue_id.in_(ids),
            IssueHistory.field == FIELD_STATUS,
        )
        .order_by(IssueHistory.created_at, IssueHistory.id),
    ).all()
    latest: dict[int, IssueHistory] = {}
    for row in rows:
        latest[row.issue_id] = row
    done_label = status_label(IssueStatus.DONE)
    times: dict[int, datetime] = {}
    for issue in done:
        event = latest.get(issue.id)
        if event is None:
            times[issue.id] = issue.created_at
        elif event.to_value == done_label:
            times[issue.id] = event.created_at
    return times


def status_label(value: IssueStatus) -> str:
    return label(value)


def type_label(value: IssueType) -> str:
    return label(value)


def priority_label(value: IssuePriority) -> str:
    return label(value)


def impact_label(value: IssueImpact | None) -> str:
    if value is None:
        return NONE
    return label(value)


def risk_assessment_label(value: IssueRiskAssessment | None) -> str:
    if value is None:
        return NONE
    return label(value)


def rewrite_saved_priority_label(
    connection: Connection,
    source: str,
    target: str,
) -> None:
    """Replace one snapshotted priority label in history and request notes."""
    params = {"source": source, "target": target, "field": FIELD_PRIORITY}
    connection.execute(
        text(
            "UPDATE issue_history SET from_value = :target "
            "WHERE field = :field AND from_value = :source"
        ),
        params,
    )
    connection.execute(
        text(
            "UPDATE issue_history SET to_value = :target "
            "WHERE field = :field AND to_value = :source"
        ),
        params,
    )
    connection.execute(
        text(
            "UPDATE request_logs "
            "SET change_note = replace(change_note, :source, :target) "
            "WHERE change_note IS NOT NULL"
        ),
        {"source": source, "target": target},
    )


def assignee_label(session: Session, user_id: int | None) -> str:
    if user_id is None:
        return UNASSIGNED
    person = session.get(User, user_id)
    if person is None:
        return UNASSIGNED
    return person.display_name


def approver_label(session: Session, user_id: int | None) -> str:
    if user_id is None:
        return NONE
    person = session.get(User, user_id)
    if person is None:
        return NONE
    return person.display_name


def sprint_label(session: Session, sprint_id: int | None) -> str:
    if sprint_id is None:
        return UNSCHEDULED
    sprint = session.get(Sprint, sprint_id)
    if sprint is None:
        return UNSCHEDULED
    return sprint.name


def parent_label(session: Session, parent_id: int | None) -> str:
    if parent_id is None:
        return NO_PARENT
    parent = session.get(Issue, parent_id)
    if parent is None:
        return NO_PARENT
    project = session.get(Project, parent.project_id)
    if project is None:
        return NO_PARENT
    return f"{project.key}-{parent.number}"


def points_label(points: int | None) -> str:
    if points is None:
        return NONE
    return str(points)


def effort_label(minutes: int | None) -> str:
    if minutes is None:
        return NONE
    return format_minutes(minutes)


def cost_label(cents: int | None, currency: str = DEFAULT_CURRENCY) -> str:
    """The unit in effect when the edit is saved. Later changes do not rewrite it."""
    if cents is None:
        return NONE
    return format_money_edit(cents, currency)


def due_label(value: datetime | None) -> str:
    if value is None:
        return NONE
    return value.strftime("%Y-%m-%d %H:%M UTC")


def text_label(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return NONE
    return cleaned


def labels_label(names: Sequence[str]) -> str:
    cleaned = [name for name in names if name]
    if not cleaned:
        return NONE
    return ", ".join(sorted(cleaned))
