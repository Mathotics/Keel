from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from keel.api.paging import PageDep, set_page_headers
from keel.api.v1.deps import ActingUserDep, SessionDep
from keel.api.v1.guards import require_project, require_sprint
from keel.db.models import Sprint
from keel.domain.access import Permission
from keel.domain.enums import SprintState
from keel.schemas.issue import IssueRead
from keel.schemas.sprint import (
    SprintCompletionRead,
    SprintCreate,
    SprintDetailRead,
    SprintRead,
    SprintStateRead,
    SprintUpdate,
)
from keel.services import auto_sprint
from keel.services import dependencies as dependency_service
from keel.services import history as history_service
from keel.services import labels as label_service
from keel.services import projects as project_service
from keel.services import sprints as sprint_service

router = APIRouter(tags=["sprints"])


def _detail(session: Session, sprint: Sprint) -> SprintDetailRead:
    project = project_service.get_project(session, sprint.project_id)
    issues = sprint_service.list_sprint_issues(session, sprint.id)
    counts = dependency_service.unresolved_blocker_counts(
        session,
        [issue.id for issue in issues],
    )
    labels = label_service.names_for_issues(session, [issue.id for issue in issues])
    return SprintDetailRead(
        **SprintRead.of(sprint).model_dump(),
        issues=IssueRead.many(issues, project, counts, labels),
    )


@router.get(
    "/projects/{project_id}/sprints",
    response_model=list[SprintRead],
    dependencies=[Depends(require_project(Permission.VIEW_SPRINTS))],
)
def list_sprints(
    project_id: int,
    session: SessionDep,
    response: Response,
    page: PageDep,
    state: SprintState | None = Query(default=None),
) -> list[SprintRead]:
    auto_sprint.ensure_open(session, project_id)
    set_page_headers(
        response,
        total=sprint_service.count_sprints(session, project_id, state),
        page=page,
    )
    return [
        SprintRead.of(sprint)
        for sprint in sprint_service.list_sprints(
            session,
            project_id,
            state,
            limit=page.limit,
            offset=page.offset,
        )
    ]


@router.post(
    "/projects/{project_id}/sprints",
    response_model=SprintRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_project(Permission.CREATE_SPRINTS))],
)
def create_sprint(
    project_id: int,
    payload: SprintCreate,
    session: SessionDep,
) -> SprintRead:
    sprint = sprint_service.create_sprint(
        session,
        project_id,
        name=payload.name,
        goal=payload.goal,
        starts_on=payload.starts_on,
        ends_on=payload.ends_on,
    )
    return SprintRead.of(sprint)


@router.get(
    "/sprints/{sprint_id}",
    response_model=SprintDetailRead,
    dependencies=[Depends(require_sprint(Permission.VIEW_SPRINTS))],
)
def read_sprint(sprint_id: int, session: SessionDep) -> SprintDetailRead:
    return _detail(session, sprint_service.get_sprint(session, sprint_id))


@router.patch(
    "/sprints/{sprint_id}",
    response_model=SprintRead,
    dependencies=[Depends(require_sprint(Permission.EDIT_SPRINTS))],
)
def update_sprint(
    sprint_id: int,
    payload: SprintUpdate,
    session: SessionDep,
) -> SprintRead:
    supplied = payload.model_fields_set
    sprint = sprint_service.update_sprint(
        session,
        sprint_id,
        name=payload.name,
        goal=payload.goal,
        starts_on=(
            payload.starts_on if "starts_on" in supplied else sprint_service.UNSET
        ),
        ends_on=payload.ends_on if "ends_on" in supplied else sprint_service.UNSET,
    )
    return SprintRead.of(sprint)


@router.delete(
    "/sprints/{sprint_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_sprint(Permission.DELETE_SPRINTS))],
)
def delete_sprint(sprint_id: int, session: SessionDep) -> None:
    auto_sprint.delete_sprint(session, sprint_id)


@router.post(
    "/sprints/{sprint_id}/start",
    response_model=SprintRead,
    dependencies=[Depends(require_sprint(Permission.START_COMPLETE_SPRINTS))],
)
def start_sprint(sprint_id: int, session: SessionDep) -> SprintRead:
    return SprintRead.of(auto_sprint.start_sprint(session, sprint_id))


@router.post(
    "/sprints/{sprint_id}/complete",
    response_model=SprintCompletionRead,
    dependencies=[Depends(require_sprint(Permission.START_COMPLETE_SPRINTS))],
)
def complete_sprint(
    sprint_id: int,
    session: SessionDep,
    acting_user: ActingUserDep,
) -> SprintCompletionRead:
    actor_name = (
        history_service.SYSTEM_ACTOR
        if acting_user is None
        else acting_user.display_name
    )
    result = auto_sprint.complete_sprint(
        session,
        sprint_id,
        actor_name=actor_name,
    )
    return SprintCompletionRead(
        sprint=SprintStateRead(id=result.sprint.id, state=result.sprint.state),
        carried_over=result.carried_over,
        carried_to_sprint_id=result.carried_to_sprint_id,
    )
