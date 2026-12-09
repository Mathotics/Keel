from sqlalchemy.orm import Session

from keel.domain.enums import DependencyKind, IssueStatus, IssueType
from keel.services import backlog as backlog_service
from keel.services import dependencies as dependency_service
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services import sprints as sprint_service


def test_the_backlog_is_unscheduled_unfinished_work_oldest_first(
    session: Session,
) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    first = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="First",
    )
    second = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Second",
    )
    done = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Done already",
    )
    issue_service.update_issue(session, done.id, status=IssueStatus.DONE)
    sprint = sprint_service.create_sprint(session, project.id, "Sprint 1")
    issue_service.update_issue(session, second.id, sprint_id=sprint.id)

    backlog = backlog_service.project_backlog(session, project.id)

    assert [item.issue.id for item in backlog] == [first.id]


def test_cancelled_unscheduled_issues_are_not_in_the_backlog(
    session: Session,
) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    open_issue = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Still open",
    )
    cancelled = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Dropped",
    )
    issue_service.update_issue(session, cancelled.id, status=IssueStatus.CANCELLED)

    backlog = backlog_service.project_backlog(session, project.id)

    assert [item.issue.id for item in backlog] == [open_issue.id]


def test_a_status_filter_narrows_the_backlog(session: Session) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    waiting = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Waiting",
    )
    started = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Started",
    )
    issue_service.update_issue(session, started.id, status=IssueStatus.IN_PROGRESS)
    open_backlog = backlog_service.project_backlog(session, project.id)
    assert [item.issue.id for item in open_backlog] == [waiting.id, started.id]

    backlog = backlog_service.project_backlog(
        session,
        project.id,
        filters=issue_service.IssueFilters(statuses=(IssueStatus.IN_PROGRESS,)),
    )

    assert [item.issue.id for item in backlog] == [started.id]


def test_backlog_rows_carry_unresolved_blocker_counts(session: Session) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    blocker = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Blocker",
    )
    waiting = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Waiting",
    )
    dependency_service.create_dependency(
        session,
        blocker.id,
        waiting.id,
        DependencyKind.BLOCKS,
    )

    by_title = {
        item.issue.title: item.unresolved_blockers
        for item in backlog_service.project_backlog(session, project.id)
    }
    assert by_title["Waiting"] == 1
    assert by_title["Blocker"] == 0
