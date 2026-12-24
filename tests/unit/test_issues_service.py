from datetime import date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from keel.db.models import Issue, Project
from keel.domain.enums import (
    INITIAL_PRIORITY,
    INITIAL_STATUS,
    IssueImpact,
    IssuePriority,
    IssueRiskAssessment,
    IssueStatus,
    IssueType,
)
from keel.domain.errors import (
    DomainError,
    DuplicateSubmitError,
    InvalidIssueError,
    InvalidParentError,
    InvalidParentTypeError,
    IssueHasChildrenError,
    NotFoundError,
    UserInUseError,
)
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services import sprints as sprint_service
from keel.services import users as user_service
from keel.services.issues import IssueFilters


@pytest.fixture
def project(session: Session) -> Project:
    return project_service.create_project(session, "KEEL", "Keel")


def make(
    session: Session,
    project: Project,
    type: IssueType = IssueType.STORY,
    title: str = "Something",
    **kwargs: object,
) -> int:
    issue = issue_service.create_issue(
        session,
        project.id,
        type=type,
        title=title,
        **kwargs,  # type: ignore[arg-type]
    )
    return issue.id


def test_issues_are_numbered_per_project(session: Session, project: Project) -> None:
    other = project_service.create_project(session, "SITE", "Site")

    first = issue_service.get_issue(session, make(session, project))
    second = issue_service.get_issue(session, make(session, project))
    elsewhere = issue_service.get_issue(session, make(session, other))

    assert (first.number, second.number, elsewhere.number) == (1, 2, 1)


def test_an_issue_is_addressable_by_its_key(session: Session, project: Project) -> None:
    issue_id = make(session, project)
    issue = issue_service.get_issue(session, issue_id)

    assert issue_service.issue_key(issue, project) == "KEEL-1"
    assert issue_service.get_issue_by_key(session, "KEEL-1").id == issue_id


def test_a_deleted_number_is_never_reused(session: Session, project: Project) -> None:
    issue_service.delete_issue(session, make(session, project))
    replacement = issue_service.get_issue(session, make(session, project))
    assert replacement.number == 2


def test_a_repeated_client_key_returns_the_first_issue(
    session: Session,
    project: Project,
) -> None:
    key = "a" * 16
    first = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Once",
        client_key=key,
    )
    second = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.EPIC,
        title="Twice",
        description="ignored",
        client_key=f"  {key}  ",
    )

    assert second.id == first.id
    assert second.title == "Once"
    assert second.description == ""
    nxt = issue_service.get_issue(session, make(session, project, title="Next"))
    assert nxt.number == 2


def test_a_key_collision_returns_the_issue_that_won(
    session: Session,
    project: Project,
) -> None:
    key = "c" * 32
    first = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Once",
        client_key=key,
    )
    session.flush()
    rival = Issue(
        project_id=project.id,
        number=project_service.next_issue_number(session, project),
        type=IssueType.STORY,
        title="Twice",
        description="ignored",
        client_key=key,
    )
    found = issue_service._flush_new_issue(session, rival, key, project.id, None)
    session.commit()

    assert found.id == first.id
    assert found.title == "Once"
    rows = session.scalars(select(Issue).where(Issue.client_key == key)).all()
    assert len(rows) == 1


def test_the_same_title_without_a_key_files_two_issues(
    session: Session,
    project: Project,
) -> None:
    first = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Same",
        client_key="",
    )
    second = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Same",
    )

    assert first.id != second.id
    assert (first.number, second.number) == (1, 2)


def test_a_client_key_from_another_reporter_is_refused(
    session: Session,
    project: Project,
) -> None:
    ada = user_service.create_user(session, "Ada")
    grace = user_service.create_user(session, "Grace")
    key = "b" * 16
    issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Ada's",
        reporter_id=ada.id,
        client_key=key,
    )
    other = project_service.create_project(session, "SITE", "Site")

    with pytest.raises(DuplicateSubmitError) as caught:
        issue_service.create_issue(
            session,
            project.id,
            type=IssueType.STORY,
            title="Grace's",
            reporter_id=grace.id,
            client_key=key,
        )
    assert caught.value.code == "issue.duplicate_submit"

    with pytest.raises(DuplicateSubmitError):
        issue_service.create_issue(
            session,
            other.id,
            type=IssueType.STORY,
            title="Elsewhere",
            reporter_id=ada.id,
            client_key=key,
        )


def test_a_malformed_client_key_is_refused(session: Session, project: Project) -> None:
    with pytest.raises(InvalidIssueError) as caught:
        issue_service.create_issue(
            session,
            project.id,
            type=IssueType.STORY,
            title="Nope",
            client_key="short",
        )
    assert caught.value.code == "issue.invalid"
    filed = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="Fresh",
        client_key=issue_service.new_client_key(),
    )
    assert filed.client_key is not None


@pytest.mark.parametrize("key", ["KEEL-99", "KEEL", "NOPE-1", "KEEL-x"])
def test_unresolvable_keys_are_not_found(
    session: Session,
    project: Project,
    key: str,
) -> None:
    with pytest.raises(NotFoundError):
        issue_service.get_issue_by_key(session, key)


def test_issues_start_in_the_first_status(session: Session, project: Project) -> None:
    issue = issue_service.get_issue(session, make(session, project))
    assert issue.status is INITIAL_STATUS is IssueStatus.TODO
    assert issue.priority is INITIAL_PRIORITY is IssuePriority.P4


def test_definition_of_done_is_blank_until_set_and_is_trimmed(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.definition_of_done == ""

    seeded = issue_service.get_issue(
        session,
        make(session, project, title="Seeded", definition_of_done="  Merged.\n"),
    )
    assert seeded.definition_of_done == "Merged."

    updated = issue_service.update_issue(
        session,
        fresh.id,
        definition_of_done="  Reviewed.  ",
    )
    assert updated.definition_of_done == "Reviewed."
    assert updated.description == ""


def test_location_is_blank_until_set_and_is_trimmed(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.location == ""

    seeded = issue_service.get_issue(
        session,
        make(session, project, title="Seeded", location="  Marina slip 2  "),
    )
    assert seeded.location == "Marina slip 2"

    updated = issue_service.update_issue(
        session,
        fresh.id,
        location="  The shed  ",
    )
    assert updated.location == "The shed"
    same = issue_service.update_issue(session, fresh.id, location="The shed")
    assert same.location == "The shed"
    cleared = issue_service.update_issue(session, fresh.id, location="  ")
    assert cleared.location == ""


def test_target_release_is_blank_until_set_and_is_trimmed(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.target_release == ""
    seeded = issue_service.get_issue(
        session,
        make(session, project, title="Seeded", target_release="  2026.12  "),
    )
    assert seeded.target_release == "2026.12"
    updated = issue_service.update_issue(
        session,
        fresh.id,
        target_release="  Spring  ",
    )
    assert updated.target_release == "Spring"
    same = issue_service.update_issue(session, fresh.id, target_release="Spring")
    assert same.target_release == "Spring"
    cleared = issue_service.update_issue(session, fresh.id, target_release="  ")
    assert cleared.target_release == ""


def test_priority_can_be_set_and_filtered(session: Session, project: Project) -> None:
    blocker = make(session, project, title="Blocker", priority=IssuePriority.P1)
    make(session, project, title="Ordinary")

    updated = issue_service.update_issue(
        session,
        blocker,
        priority=IssuePriority.P2,
    )
    assert updated.priority is IssuePriority.P2

    found = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(priority=IssuePriority.P2),
    )
    assert [issue.id for issue in found] == [blocker]


def test_list_issues_returns_one_page_in_number_order(
    session: Session,
    project: Project,
) -> None:
    for title in ("One", "Two", "Three"):
        make(session, project, title=title)

    page = issue_service.list_issues(session, project.id, limit=1, offset=1)

    assert [issue.number for issue in page] == [2]
    assert [issue.title for issue in page] == ["Two"]


def test_cancelling_a_parent_leaves_children_unchanged(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = make(session, project, IssueType.STORY, "Story", parent_id=epic)
    issue_service.update_issue(session, epic, status=IssueStatus.CANCELLED)

    assert issue_service.get_issue(session, story).status is IssueStatus.TODO
    reopened = issue_service.update_issue(
        session,
        epic,
        status=IssueStatus.TODO,
    )
    assert reopened.status is IssueStatus.TODO


def test_a_blank_title_is_refused(session: Session, project: Project) -> None:
    with pytest.raises(InvalidIssueError):
        make(session, project, title="  ")


def test_a_story_may_sit_under_an_epic(session: Session, project: Project) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = issue_service.get_issue(
        session,
        make(session, project, IssueType.STORY, "Story", parent_id=epic),
    )
    assert story.parent_id == epic


def test_a_subtask_under_an_epic_is_refused(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    with pytest.raises(InvalidParentTypeError) as caught:
        make(session, project, IssueType.SUBTASK, "Subtask", parent_id=epic)
    assert caught.value.code == "issue.invalid_parent_type"


def test_an_epic_with_a_parent_is_refused(session: Session, project: Project) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    with pytest.raises(InvalidParentTypeError):
        make(session, project, IssueType.EPIC, "Second", parent_id=epic)


def test_a_parent_in_another_project_is_refused(
    session: Session,
    project: Project,
) -> None:
    other = project_service.create_project(session, "SITE", "Site")
    foreign_epic = make(session, other, IssueType.EPIC, "Epic")

    with pytest.raises(InvalidParentError) as caught:
        make(session, project, IssueType.STORY, "Story", parent_id=foreign_epic)
    assert caught.value.code == "issue.invalid_parent"


def test_an_inverted_hierarchy_is_refused(session: Session, project: Project) -> None:
    """The type rules catch this before the cycle guard ever sees it.

    They also make a type-legal cycle unreachable, so the cycle guard is
    exercised directly in the hierarchy tests rather than through a service.
    """
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = make(session, project, IssueType.STORY, "Story", parent_id=epic)

    with pytest.raises(InvalidParentTypeError):
        issue_service.update_issue(session, epic, parent_id=story)


def test_an_issue_cannot_parent_itself(session: Session, project: Project) -> None:
    story = make(session, project, IssueType.STORY, "Story")

    with pytest.raises(DomainError):
        issue_service.update_issue(session, story, parent_id=story)


def test_a_parent_can_be_cleared(session: Session, project: Project) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = make(session, project, IssueType.STORY, "Story", parent_id=epic)

    updated = issue_service.update_issue(session, story, parent_id=None)
    assert updated.parent_id is None


def test_an_unmentioned_parent_survives_an_update(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = make(session, project, IssueType.STORY, "Story", parent_id=epic)

    updated = issue_service.update_issue(session, story, title="Renamed")
    assert updated.parent_id == epic


def test_a_type_change_its_children_forbid_is_refused(
    session: Session,
    project: Project,
) -> None:
    story = make(session, project, IssueType.STORY, "Story")
    make(session, project, IssueType.SUBTASK, "Subtask", parent_id=story)

    with pytest.raises(InvalidParentTypeError):
        issue_service.update_issue(session, story, type=IssueType.EPIC)


def test_a_type_change_its_parent_forbids_is_refused(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = make(session, project, IssueType.STORY, "Story", parent_id=epic)

    with pytest.raises(InvalidParentTypeError):
        issue_service.update_issue(session, story, type=IssueType.SUBTASK)


def test_deleting_an_issue_with_children_is_refused(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    make(session, project, IssueType.STORY, "Story", parent_id=epic)

    with pytest.raises(IssueHasChildrenError) as caught:
        issue_service.delete_issue(session, epic)
    assert caught.value.code == "issue.has_children"


def test_deleting_a_childless_issue_succeeds(
    session: Session,
    project: Project,
) -> None:
    issue_id = make(session, project)
    issue_service.delete_issue(session, issue_id)

    with pytest.raises(NotFoundError):
        issue_service.get_issue(session, issue_id)


def test_a_user_named_on_an_issue_cannot_be_deleted(
    session: Session,
    project: Project,
) -> None:
    user = user_service.create_user(session, "Ada")
    make(session, project, reporter_id=user.id)

    with pytest.raises(UserInUseError) as caught:
        user_service.delete_user(session, user.id)
    assert caught.value.code == "user.in_use"


def test_an_unreferenced_user_can_still_be_deleted(session: Session) -> None:
    user = user_service.create_user(session, "Ada")
    user_service.delete_user(session, user.id)

    with pytest.raises(NotFoundError):
        user_service.get_user(session, user.id)


def test_effort_is_stored_as_minutes(session: Session, project: Project) -> None:
    issue = issue_service.get_issue(
        session,
        make(session, project, estimate_minutes=90),
    )
    assert issue.estimate_minutes == 90
    assert issue.remaining_minutes == 90
    assert issue.spent_minutes is None

    updated = issue_service.update_issue(
        session,
        issue.id,
        remaining_minutes=45,
        estimate_minutes=120,
    )
    assert updated.estimate_minutes == 120
    assert updated.remaining_minutes == 45

    cleared = issue_service.update_issue(session, issue.id, estimate_minutes=None)
    assert cleared.estimate_minutes is None
    assert cleared.remaining_minutes == 45


def test_remaining_stays_unset_when_there_is_no_estimate(
    session: Session,
    project: Project,
) -> None:
    issue = issue_service.get_issue(session, make(session, project))
    assert issue.estimate_minutes is None
    assert issue.remaining_minutes is None


def test_negative_effort_is_refused(session: Session, project: Project) -> None:
    with pytest.raises(InvalidIssueError):
        make(session, project, estimate_minutes=-1)


def test_time_spent_is_independent_of_the_estimate(
    session: Session,
    project: Project,
) -> None:
    issue = issue_service.get_issue(
        session,
        make(session, project, estimate_minutes=90, spent_minutes=30),
    )
    assert issue.estimate_minutes == 90
    assert issue.remaining_minutes == 90
    assert issue.spent_minutes == 30

    cleared = issue_service.update_issue(session, issue.id, spent_minutes=None)
    assert cleared.spent_minutes is None
    assert cleared.estimate_minutes == 90

    with pytest.raises(InvalidIssueError):
        issue_service.update_issue(session, issue.id, spent_minutes=-5)


def test_story_points_are_a_whole_number_on_the_issue(
    session: Session,
    project: Project,
) -> None:
    issue = issue_service.get_issue(session, make(session, project, story_points=5))
    assert issue.story_points == 5
    cleared = issue_service.update_issue(session, issue.id, story_points=None)
    assert cleared.story_points is None
    with pytest.raises(InvalidIssueError):
        issue_service.update_issue(session, issue.id, story_points=-1)


def test_approver_is_an_optional_user_on_the_issue(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.approver_id is None
    ada = user_service.create_user(session, "Ada")
    issue = issue_service.get_issue(
        session,
        make(session, project, title="Needs a nod", approver_id=ada.id),
    )
    assert issue.approver_id == ada.id
    cleared = issue_service.update_issue(session, issue.id, approver_id=None)
    assert cleared.approver_id is None
    with pytest.raises(NotFoundError):
        issue_service.update_issue(session, issue.id, approver_id=999)


def test_an_approver_cannot_be_deleted(
    session: Session,
    project: Project,
) -> None:
    ada = user_service.create_user(session, "Ada")
    make(session, project, approver_id=ada.id)
    with pytest.raises(UserInUseError) as caught:
        user_service.delete_user(session, ada.id)
    assert caught.value.code == "user.in_use"


def test_impact_is_an_optional_rank_on_the_issue(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.impact is None
    issue = issue_service.get_issue(
        session,
        make(session, project, title="Severe", impact=IssueImpact.HIGH),
    )
    assert issue.impact is IssueImpact.HIGH
    cleared = issue_service.update_issue(session, issue.id, impact=None)
    assert cleared.impact is None
    assert issue_service.parse_impact("") is None
    assert issue_service.parse_impact(" critical ") is IssueImpact.CRITICAL
    with pytest.raises(InvalidIssueError):
        issue_service.parse_impact("urgent")


def test_risk_assessment_is_an_optional_rank_on_the_issue(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.risk_assessment is None
    issue = issue_service.get_issue(
        session,
        make(
            session,
            project,
            title="Likely",
            risk_assessment=IssueRiskAssessment.HIGH,
        ),
    )
    assert issue.risk_assessment is IssueRiskAssessment.HIGH
    cleared = issue_service.update_issue(session, issue.id, risk_assessment=None)
    assert cleared.risk_assessment is None
    assert issue_service.parse_risk_assessment("") is None
    assert (
        issue_service.parse_risk_assessment(" critical ")
        is IssueRiskAssessment.CRITICAL
    )
    with pytest.raises(InvalidIssueError):
        issue_service.parse_risk_assessment("urgent")


def test_business_value_is_a_whole_number_on_the_issue(
    session: Session,
    project: Project,
) -> None:
    fresh = issue_service.get_issue(session, make(session, project))
    assert fresh.business_value is None
    issue = issue_service.get_issue(
        session, make(session, project, title="Valued", business_value=13)
    )
    assert issue.business_value == 13
    cleared = issue_service.update_issue(session, issue.id, business_value=None)
    assert cleared.business_value is None
    with pytest.raises(InvalidIssueError):
        issue_service.update_issue(session, issue.id, business_value=-1)
    assert issue_service.parse_business_value("") is None
    assert issue_service.parse_business_value(" 8 ") == 8
    with pytest.raises(InvalidIssueError):
        issue_service.parse_business_value("1.5")


def test_time_spent_rolls_up_including_cancelled_descendants(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic", spent_minutes=10)
    dropped = make(
        session,
        project,
        IssueType.STORY,
        "Dropped",
        parent_id=epic,
        spent_minutes=20,
    )
    make(
        session,
        project,
        IssueType.STORY,
        "Open",
        parent_id=epic,
        spent_minutes=5,
    )
    issue_service.update_issue(session, dropped, status=IssueStatus.CANCELLED)

    rollup = issue_service.issue_rollup(session, epic)
    assert rollup.spent_minutes == 35
    assert issue_service.get_issue(session, epic).spent_minutes == 10


def test_cost_is_stored_as_cents_and_rolls_up_without_replacing_own(
    session: Session,
    project: Project,
) -> None:
    epic = make(
        session,
        project,
        IssueType.EPIC,
        "Epic",
        planned_value_cents=10000,
        earned_value_cents=4000,
        actual_cost_cents=5000,
    )
    story = make(
        session,
        project,
        IssueType.STORY,
        "Story",
        parent_id=epic,
        planned_value_cents=5000,
        earned_value_cents=5000,
        actual_cost_cents=2500,
    )
    issue_service.update_issue(session, story, actual_cost_cents=None)

    own = issue_service.get_issue(session, epic)
    assert own.planned_value_cents == 10000
    assert own.earned_value_cents == 4000
    assert own.actual_cost_cents == 5000
    child = issue_service.get_issue(session, story)
    assert child.actual_cost_cents is None

    rollup = issue_service.issue_rollup(session, epic)
    assert rollup.planned_value_cents == 15000
    assert rollup.earned_value_cents == 9000
    assert rollup.actual_cost_cents == 5000
    assert rollup.budget_at_completion_cents == 15000
    assert own.planned_value_cents == 10000


def test_a_new_issue_leaves_cost_unset(session: Session, project: Project) -> None:
    issue = issue_service.get_issue(session, make(session, project))
    assert issue.planned_value_cents is None
    assert issue.earned_value_cents is None
    assert issue.actual_cost_cents is None


def test_negative_cost_is_refused(session: Session, project: Project) -> None:
    with pytest.raises(InvalidIssueError):
        make(session, project, planned_value_cents=-1)


def test_rollup_covers_the_issue_and_its_descendants(
    session: Session,
    project: Project,
) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic", estimate_minutes=120)
    story = make(
        session,
        project,
        IssueType.STORY,
        "Story",
        parent_id=epic,
        estimate_minutes=60,
        remaining_minutes=30,
    )
    make(
        session,
        project,
        IssueType.SUBTASK,
        "Done",
        parent_id=story,
        estimate_minutes=30,
        remaining_minutes=0,
    )
    issue_service.update_issue(
        session,
        issue_service.list_children(session, story)[0].id,
        status=IssueStatus.DONE,
    )

    rollup = issue_service.issue_rollup(session, epic)
    assert rollup.estimate_minutes == 210
    assert rollup.remaining_minutes == 150
    assert rollup.descendants == 2
    assert rollup.descendants_done == 1
    assert rollup.descendants_cancelled == 0
    own = issue_service.get_issue(session, epic)
    assert own.estimate_minutes == 120


def test_filters_narrow_the_list(session: Session, project: Project) -> None:
    epic = make(session, project, IssueType.EPIC, "Epic")
    story = make(session, project, IssueType.STORY, "Story", parent_id=epic)
    issue_service.update_issue(session, story, status=IssueStatus.DONE)

    by_type = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(type=IssueType.STORY),
    )
    by_status = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(status=IssueStatus.DONE),
    )
    by_parent = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(parent_id=epic),
    )

    assert [i.id for i in by_type] == [story]
    assert [i.id for i in by_status] == [story]
    assert [i.id for i in by_parent] == [story]


def test_assignee_filters_narrow_the_list(session: Session, project: Project) -> None:
    ada = user_service.create_user(session, "Ada")
    assigned = make(session, project, title="Assigned", assignee_id=ada.id)
    open_id = make(session, project, title="Open")

    by_person = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(assignee_id=ada.id),
    )
    unassigned = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(unassigned=True),
    )

    assert [i.id for i in by_person] == [assigned]
    assert [i.id for i in unassigned] == [open_id]


def test_label_filters_narrow_the_list(session: Session, project: Project) -> None:
    tagged = make(session, project, title="Tagged", labels=["urgent"])
    bare = make(session, project, title="Bare")

    by_name = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(label="urgent"),
    )
    unlabeled = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(unlabeled=True),
    )

    assert [i.id for i in by_name] == [tagged]
    assert [i.id for i in unlabeled] == [bare]


def test_start_and_due_ranges_keep_issues_on_those_days(
    session: Session,
    project: Project,
) -> None:
    on_day = make(
        session,
        project,
        title="On the day",
        start_at=datetime(2026, 10, 10, 23, 30),
        due_at=datetime(2026, 10, 20, 0, 0),
    )
    next_morning = make(
        session,
        project,
        title="Next morning",
        start_at=datetime(2026, 10, 11, 0, 0),
        due_at=datetime(2026, 10, 21, 8, 0),
    )
    make(session, project, title="Undated")

    by_start = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(start_from=date(2026, 10, 10), start_to=date(2026, 10, 10)),
    )
    by_due = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(due_from=date(2026, 10, 21)),
    )
    both = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(start_from=date(2026, 10, 10), due_to=date(2026, 10, 20)),
    )
    open_ended = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(start_to=date(2026, 10, 10)),
    )

    assert [issue.id for issue in by_start] == [on_day]
    assert [issue.id for issue in by_due] == [next_morning]
    assert [issue.id for issue in both] == [on_day]
    assert [issue.id for issue in open_ended] == [on_day]


def test_counts_cover_every_status(session: Session, project: Project) -> None:
    make(session, project)
    counts = issue_service.count_by_status(session, project.id)

    assert counts[IssueStatus.TODO] == 1
    assert counts[IssueStatus.DONE] == 0
    assert counts[IssueStatus.CANCELLED] == 0
    assert len(counts) == len(IssueStatus)


def test_deleting_a_project_takes_its_issues(
    session: Session,
    project: Project,
) -> None:
    issue_id = make(session, project)
    project_service.delete_project(session, project.id)
    session.expire_all()

    with pytest.raises(NotFoundError):
        issue_service.get_issue(session, issue_id)


def test_a_due_date_round_trips(session: Session, project: Project) -> None:
    due = datetime(2026, 9, 15, 17, 0)
    issue = issue_service.get_issue(
        session,
        make(session, project, due_at=due),
    )
    assert issue.due_at == due

    cleared = issue_service.update_issue(session, issue.id, due_at=None)
    assert cleared.due_at is None


def test_a_start_date_round_trips(session: Session, project: Project) -> None:
    start = datetime(2026, 9, 14, 9, 0)
    issue = issue_service.get_issue(
        session,
        make(session, project, start_at=start),
    )
    assert issue.start_at == start

    cleared = issue_service.update_issue(session, issue.id, start_at=None)
    assert cleared.start_at is None


def test_start_after_due_is_refused(session: Session, project: Project) -> None:
    with pytest.raises(InvalidIssueError, match="Start cannot be after due"):
        make(
            session,
            project,
            start_at=datetime(2026, 9, 16, 9, 0),
            due_at=datetime(2026, 9, 15, 17, 0),
        )


def test_updating_start_after_due_is_refused(
    session: Session,
    project: Project,
) -> None:
    issue_id = make(session, project, due_at=datetime(2026, 9, 15, 17, 0))
    with pytest.raises(InvalidIssueError, match="Start cannot be after due"):
        issue_service.update_issue(
            session,
            issue_id,
            start_at=datetime(2026, 9, 16, 9, 0),
        )


def test_created_at_is_set_on_insert(session: Session, project: Project) -> None:
    issue = issue_service.get_issue(session, make(session, project))
    assert issue.created_at is not None
    assert issue.updated_at is not None


def test_a_malformed_due_date_is_refused() -> None:
    with pytest.raises(InvalidIssueError):
        issue_service.parse_due_at("next tuesday")


def test_a_blank_due_date_is_absent() -> None:
    assert issue_service.parse_due_at("  ") is None


def test_a_due_date_with_a_timezone_is_stored_naive_utc() -> None:
    parsed = issue_service.parse_due_at("2026-09-15T13:00:00-04:00")
    assert parsed == datetime(2026, 9, 15, 17, 0)
    assert parsed.tzinfo is None


def test_an_issue_can_still_be_assigned_to_a_completed_sprint(
    session: Session,
    project: Project,
) -> None:
    past = sprint_service.create_sprint(session, project.id, "Past")
    held = make(session, project, title="Held", sprint_id=past.id)
    issue_service.update_issue(session, held, status=IssueStatus.DONE)
    sprint_service.start_sprint(session, past.id)
    sprint_service.complete_sprint(session, past.id)

    waiting = make(session, project, title="Waiting")
    issue_service.update_issue(session, waiting, sprint_id=past.id)
    assert issue_service.get_issue(session, waiting).sprint_id == past.id
    born = make(session, project, title="Born late", sprint_id=past.id)
    assert issue_service.get_issue(session, born).sprint_id == past.id

    issue_service.update_issue(session, held, title="Still held")
    assert issue_service.get_issue(session, held).sprint_id == past.id
