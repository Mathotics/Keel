from collections.abc import Sequence

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from keel.api.paging import PageDep, set_page_headers
from keel.api.v1.deps import ActingUserDep, SessionDep
from keel.api.v1.guards import (
    AccessDep,
    guard_other_project,
    require_issue,
    require_issue_update,
    require_project,
)
from keel.db.models import Issue, Project
from keel.domain.access import Permission
from keel.domain.enums import IssuePriority, IssueStatus, IssueType
from keel.schemas.history import CompletionTimeRead, HistoryEventRead
from keel.schemas.issue import IssueCreate, IssueRead, IssueUpdate
from keel.services import access as access_service
from keel.services import dependencies as dependency_service
from keel.services import history as history_service
from keel.services import issues as issue_service
from keel.services import labels as label_service
from keel.services import projects as project_service
from keel.services import series_tree
from keel.services.issues import IssueFilters

router = APIRouter(tags=["issues"])


def _item_title(session: Session, issue: Issue) -> str | None:
    if issue.series_item_id is None:
        return None
    found = series_tree.item_titles(session, [issue.series_item_id])
    return found.get(issue.series_item_id)


def _read(session: Session, issue: Issue) -> IssueRead:
    project = project_service.get_project(session, issue.project_id)
    counts = dependency_service.unresolved_blocker_counts(session, (issue.id,))
    return IssueRead.of(
        issue,
        project,
        counts.get(issue.id, 0),
        issue_service.issue_rollup(session, issue.id),
        labels=label_service.names_for_issue(session, issue.id),
        series_item_title=_item_title(session, issue),
    )


def _reads(
    session: Session,
    issues: Sequence[Issue],
    project: Project,
) -> list[IssueRead]:
    counts = dependency_service.unresolved_blocker_counts(
        session,
        [issue.id for issue in issues],
    )
    labels = label_service.names_for_issues(session, [issue.id for issue in issues])
    titles = series_tree.item_titles(
        session,
        [issue.series_item_id for issue in issues if issue.series_item_id is not None],
    )
    return IssueRead.many(issues, project, counts, labels, titles)


@router.get(
    "/projects/{project_id}/issues",
    response_model=list[IssueRead],
    dependencies=[Depends(require_project(Permission.VIEW_ISSUES))],
)
def list_issues(
    project_id: int,
    session: SessionDep,
    response: Response,
    page: PageDep,
    type: IssueType | None = Query(default=None),
    status_: IssueStatus | None = Query(default=None, alias="status"),
    priority: IssuePriority | None = Query(default=None),
    assignee_id: int | None = Query(default=None),
    parent_id: int | None = Query(default=None),
    sprint_id: int | None = Query(default=None),
    unscheduled: bool = Query(default=False),
    label: str | None = Query(default=None),
    unlabeled: bool = Query(default=False),
) -> list[IssueRead]:
    project = project_service.get_project(session, project_id)
    filters = IssueFilters(
        type=type,
        status=status_,
        priority=priority,
        assignee_id=assignee_id,
        parent_id=parent_id,
        sprint_id=sprint_id,
        unscheduled=unscheduled,
        label=_normalized_label(label),
        unlabeled=unlabeled,
    )
    set_page_headers(
        response,
        total=issue_service.count_issues(session, project.id, filters),
        page=page,
    )
    found = issue_service.list_issues(
        session,
        project.id,
        filters,
        limit=page.limit,
        offset=page.offset,
    )
    return _reads(session, found, project)


@router.get(
    "/projects/{project_id}/completion-times",
    response_model=list[CompletionTimeRead],
    dependencies=[Depends(require_project(Permission.VIEW_ISSUES))],
)
def list_completion_times(
    project_id: int,
    session: SessionDep,
    response: Response,
    page: PageDep,
) -> list[CompletionTimeRead]:
    """When each Done issue in the project was completed, one page at a time."""
    project = project_service.get_project(session, project_id)
    times, total = history_service.page_completion_times(
        session,
        project.id,
        limit=page.limit,
        offset=page.offset,
    )
    set_page_headers(response, total=total, page=page)
    return [
        CompletionTimeRead(issue_id=issue_id, completed_at=moment)
        for issue_id, moment in times
    ]


@router.post(
    "/projects/{project_id}/issues",
    response_model=IssueRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_project(Permission.CREATE_ISSUES))],
)
def create_issue(
    project_id: int,
    payload: IssueCreate,
    session: SessionDep,
    acting_user: ActingUserDep,
    access: AccessDep,
) -> IssueRead:
    if payload.parent_id is not None:
        guard_other_project(
            session,
            access,
            project_id,
            access_service.project_of_issue(session, payload.parent_id),
            Permission.CREATE_ISSUES,
        )
    if payload.sprint_id is not None:
        guard_other_project(
            session,
            access,
            project_id,
            access_service.project_of_sprint(session, payload.sprint_id),
            Permission.UPDATE_ISSUES,
        )
    issue = issue_service.create_issue(
        session,
        project_id,
        type=payload.type,
        title=payload.title,
        description=payload.description,
        definition_of_done=payload.definition_of_done,
        location=payload.location,
        target_release=payload.target_release,
        status=payload.status,
        priority=payload.priority,
        impact=payload.impact,
        risk_assessment=payload.risk_assessment,
        parent_id=payload.parent_id,
        sprint_id=payload.sprint_id,
        reporter_id=None if acting_user is None else acting_user.id,
        assignee_id=payload.assignee_id,
        approver_id=payload.approver_id,
        start_at=payload.start_at,
        due_at=payload.due_at,
        estimate_minutes=payload.estimate_minutes,
        remaining_minutes=payload.remaining_minutes,
        spent_minutes=payload.spent_minutes,
        story_points=payload.story_points,
        business_value=payload.business_value,
        planned_value_cents=payload.planned_value_cents,
        earned_value_cents=payload.earned_value_cents,
        actual_cost_cents=payload.actual_cost_cents,
        labels=payload.labels,
        client_key=payload.client_key,
    )
    return _read(session, issue)


@router.get(
    "/issues/{issue_id}",
    response_model=IssueRead,
    dependencies=[Depends(require_issue(Permission.VIEW_ISSUES))],
)
def read_issue(issue_id: int, session: SessionDep) -> IssueRead:
    return _read(session, issue_service.get_issue(session, issue_id))


@router.get(
    "/issues/{issue_id}/history",
    response_model=list[HistoryEventRead],
    dependencies=[Depends(require_issue(Permission.VIEW_ISSUES))],
)
def read_history(
    issue_id: int,
    session: SessionDep,
    response: Response,
    page: PageDep,
) -> list[HistoryEventRead]:
    """Field changes for one issue, oldest first."""
    set_page_headers(
        response,
        total=history_service.count_history(session, issue_id),
        page=page,
    )
    return [
        HistoryEventRead.model_validate(event)
        for event in history_service.list_history(
            session,
            issue_id,
            limit=page.limit,
            offset=page.offset,
        )
    ]


@router.get(
    "/issues/{issue_id}/children",
    response_model=list[IssueRead],
    dependencies=[Depends(require_issue(Permission.VIEW_ISSUES))],
)
def read_children(issue_id: int, session: SessionDep) -> list[IssueRead]:
    issue = issue_service.get_issue(session, issue_id)
    project = project_service.get_project(session, issue.project_id)
    children = issue_service.list_children(session, issue.id)
    return _reads(session, children, project)


@router.patch(
    "/issues/{issue_id}",
    response_model=IssueRead,
    dependencies=[Depends(require_issue_update)],
)
def update_issue(
    issue_id: int,
    payload: IssueUpdate,
    session: SessionDep,
    acting_user: ActingUserDep,
) -> IssueRead:
    supplied = payload.model_fields_set
    actor_name = (
        history_service.SYSTEM_ACTOR
        if acting_user is None
        else acting_user.display_name
    )
    issue = issue_service.update_issue(
        session,
        issue_id,
        type=payload.type,
        title=payload.title,
        description=payload.description,
        definition_of_done=payload.definition_of_done,
        location=payload.location,
        target_release=payload.target_release,
        status=payload.status,
        priority=payload.priority,
        impact=payload.impact if "impact" in supplied else issue_service.UNSET,
        risk_assessment=(
            payload.risk_assessment
            if "risk_assessment" in supplied
            else issue_service.UNSET
        ),
        parent_id=payload.parent_id if "parent_id" in supplied else issue_service.UNSET,
        sprint_id=payload.sprint_id if "sprint_id" in supplied else issue_service.UNSET,
        assignee_id=(
            payload.assignee_id if "assignee_id" in supplied else issue_service.UNSET
        ),
        approver_id=(
            payload.approver_id if "approver_id" in supplied else issue_service.UNSET
        ),
        due_at=payload.due_at if "due_at" in supplied else issue_service.UNSET,
        start_at=payload.start_at if "start_at" in supplied else issue_service.UNSET,
        estimate_minutes=(
            payload.estimate_minutes
            if "estimate_minutes" in supplied
            else issue_service.UNSET
        ),
        remaining_minutes=(
            payload.remaining_minutes
            if "remaining_minutes" in supplied
            else issue_service.UNSET
        ),
        spent_minutes=(
            payload.spent_minutes
            if "spent_minutes" in supplied
            else issue_service.UNSET
        ),
        story_points=(
            payload.story_points if "story_points" in supplied else issue_service.UNSET
        ),
        business_value=(
            payload.business_value
            if "business_value" in supplied
            else issue_service.UNSET
        ),
        planned_value_cents=(
            payload.planned_value_cents
            if "planned_value_cents" in supplied
            else issue_service.UNSET
        ),
        earned_value_cents=(
            payload.earned_value_cents
            if "earned_value_cents" in supplied
            else issue_service.UNSET
        ),
        actual_cost_cents=(
            payload.actual_cost_cents
            if "actual_cost_cents" in supplied
            else issue_service.UNSET
        ),
        labels=(payload.labels or () if "labels" in supplied else issue_service.UNSET),
        actor_name=actor_name,
    )
    return _read(session, issue)


@router.delete(
    "/issues/{issue_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_issue(Permission.DELETE_ISSUES))],
)
def delete_issue(issue_id: int, session: SessionDep) -> None:
    issue_service.delete_issue(session, issue_id)


def _normalized_label(raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    from keel.domain.labels import normalize_label_name

    return normalize_label_name(raw)
