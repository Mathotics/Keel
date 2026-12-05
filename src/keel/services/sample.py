"""A worktree database that looks like someone has been using Keel.

The phone emulator signs into this file. It is not the shared development
database and it is not production.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from keel.db.engine import (
    create_db_engine,
    create_session_factory,
    database_file,
    ensure_database_directory,
)
from keel.db.models import Issue, Series, Sprint
from keel.db.revision import alembic_config, upgrade_to_head
from keel.db.worktree import WORKTREE_DATABASE
from keel.domain.access import RoleCode
from keel.domain.enums import (
    DependencyKind,
    IssuePriority,
    IssueStatus,
    IssueType,
    RecurrenceFreq,
    SeriesSpawnMode,
    SeriesSprintBasis,
)
from keel.services import access as access_service
from keel.services import comments as comment_service
from keel.services import dependencies as dependency_service
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services import series as series_service
from keel.services import sprints as sprint_service
from keel.services import users as user_service
from keel.services.passwords import verify_password


class SampleDatabaseError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class SampleReport:
    path: Path
    people: int
    projects: int
    sprints: int
    issues: int
    series: int


def worktree_sample_path(cwd: Path, url: str) -> Path:
    """The database file when it is this worktree's private file."""
    path = database_file(url)
    expected = (cwd / WORKTREE_DATABASE).resolve()
    if path is None or path.resolve() != expected:
        raise SampleDatabaseError(
            "keel db sample only replaces the worktree database at "
            f"{WORKTREE_DATABASE.as_posix()}."
        )
    return expected


def install_worktree_sample(cwd: Path, url: str) -> SampleReport:
    """Delete the worktree database, migrate it, and load the sample."""
    path = worktree_sample_path(cwd, url)
    _remove_sqlite(path)
    ensure_database_directory(url)
    upgrade_to_head(alembic_config(url))
    engine = create_db_engine(url)
    try:
        with create_session_factory(engine)() as session:
            load_sample(session)
            people = len(user_service.list_users(session))
            projects = len(project_service.list_projects(session))
            sprints = _count(session, Sprint)
            issues = _count(session, Issue)
            series = _count(session, Series)
            session.commit()
    finally:
        engine.dispose()
    return SampleReport(
        path=path,
        people=people,
        projects=projects,
        sprints=sprints,
        issues=issues,
        series=series,
    )


def load_sample(session: Session) -> None:
    """Fill an empty, migrated database. ``keel`` / ``keel`` remains the owner."""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    owner = user_service.ensure_default_user(session, None)
    access_service.ensure_global_roles(session)
    if not verify_password(owner.password_hash or "", user_service.SEEDED_PASSWORD):
        raise SampleDatabaseError("The sample sign-in account was not created.")

    avery = user_service.create_user(session, "Avery Chen", username="avery")
    blake = user_service.create_user(session, "Blake Ortiz", username="blake")
    casey = user_service.create_user(session, "Casey Nguyen", username="casey")

    house = project_service.create_project(
        session,
        "HOUSE",
        "House chores",
        "Maintenance and rooms around the house.",
    )
    campaign = project_service.create_project(
        session,
        "CAMP",
        "Product launch campaign",
        "The work to brief, produce, and launch the spring campaign.",
    )
    access_service.set_project_role(session, avery.id, house.id, RoleCode.PROJECT_OWNER)
    access_service.set_project_role(session, avery.id, campaign.id, RoleCode.VIEWER)
    access_service.set_project_role(session, blake.id, house.id, RoleCode.CONTRIBUTOR)
    access_service.set_project_role(session, blake.id, campaign.id, RoleCode.VIEWER)
    access_service.set_project_role(session, casey.id, house.id, RoleCode.VIEWER)

    house_done = sprint_service.create_sprint(
        session,
        house.id,
        "Sprint 12",
        "Close out the small indoor jobs.",
        starts_on=monday - timedelta(days=14),
        ends_on=monday - timedelta(days=1),
    )
    sprint_service.start_sprint(session, house_done.id)
    issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Replace the hallway runner",
        description="The old runner is torn at the top of the stairs.",
        definition_of_done="The new runner lies flat and the old one is out.",
        location="Upstairs hall",
        status=IssueStatus.DONE,
        priority=IssuePriority.P4,
        reporter_id=avery.id,
        assignee_id=owner.id,
        start_at=_at(monday - timedelta(days=12)),
        due_at=_at(monday - timedelta(days=8), hour=17),
        sprint_id=house_done.id,
        estimate_minutes=90,
        remaining_minutes=0,
        spent_minutes=80,
        labels=("indoor",),
    )
    sprint_service.complete_sprint(session, house_done.id, actor_name="Avery Chen")

    house_now = sprint_service.create_sprint(
        session,
        house.id,
        "Sprint 13",
        "Keep the active rooms usable.",
        starts_on=monday,
        ends_on=monday + timedelta(days=13),
    )
    sprint_service.start_sprint(session, house_now.id)
    house_next = sprint_service.create_sprint(
        session,
        house.id,
        "Sprint 14",
        "Start the outdoor work while the weather holds.",
        starts_on=monday + timedelta(days=14),
        ends_on=monday + timedelta(days=27),
    )
    campaign_now = sprint_service.create_sprint(
        session,
        campaign.id,
        "Creative review",
        "Agree the brief, the copy, and the media plan.",
        starts_on=monday,
        ends_on=monday + timedelta(days=13),
    )
    sprint_service.start_sprint(session, campaign_now.id)
    sprint_service.create_sprint(
        session,
        campaign.id,
        "Launch week",
        "Publish the campaign and watch the first results.",
        starts_on=monday + timedelta(days=14),
        ends_on=monday + timedelta(days=27),
    )

    epic = issue_service.create_issue(
        session,
        house.id,
        IssueType.EPIC,
        "Spring maintenance",
        description="The jobs that have to happen before summer.",
        definition_of_done="The porch, gutters, and safety checks are finished.",
        reporter_id=owner.id,
        assignee_id=avery.id,
        priority=IssuePriority.P3,
        sprint_id=house_now.id,
    )
    porch = issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Fix the porch light",
        description="The fixture flickers and the switch feels loose.",
        definition_of_done="The light stays on after dark and the switch is firm.",
        location="Front porch",
        status=IssueStatus.TODO,
        priority=IssuePriority.P2,
        parent_id=epic.id,
        reporter_id=avery.id,
        assignee_id=owner.id,
        start_at=_at(today),
        due_at=_at(today + timedelta(days=3), hour=18),
        sprint_id=house_now.id,
        estimate_minutes=120,
        remaining_minutes=120,
        story_points=3,
        labels=("outdoor",),
    )
    issue_service.update_issue(
        session,
        porch.id,
        status=IssueStatus.IN_PROGRESS,
        remaining_minutes=45,
        actor_name="Avery Chen",
    )
    issue_service.create_issue(
        session,
        house.id,
        IssueType.SUBTASK,
        "Buy the porch bulb",
        description="Warm LED, the same base as the old bulb.",
        definition_of_done="The bulb is in the house.",
        location="Hardware store",
        status=IssueStatus.DONE,
        priority=IssuePriority.P4,
        parent_id=porch.id,
        reporter_id=blake.id,
        assignee_id=blake.id,
        sprint_id=house_now.id,
        estimate_minutes=30,
        remaining_minutes=0,
        spent_minutes=25,
    )
    issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Paint the hallway",
        description="The patch by the stairs does not match the rest of the wall.",
        definition_of_done="The patch is the same color as the surrounding wall.",
        location="Upstairs hall",
        status=IssueStatus.IN_REVIEW,
        priority=IssuePriority.P3,
        parent_id=epic.id,
        reporter_id=owner.id,
        assignee_id=avery.id,
        start_at=_at(today - timedelta(days=2)),
        due_at=_at(today + timedelta(days=5), hour=16),
        sprint_id=house_now.id,
        estimate_minutes=240,
        remaining_minutes=60,
        spent_minutes=180,
        labels=("indoor",),
    )
    issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Replace the smoke detector batteries",
        description="The upstairs detector chirps overnight.",
        definition_of_done="Both detectors are silent and dated for next year.",
        location="Upstairs hall",
        status=IssueStatus.BLOCKED,
        priority=IssuePriority.P1,
        parent_id=epic.id,
        reporter_id=casey.id,
        assignee_id=owner.id,
        start_at=_at(today),
        due_at=_at(today + timedelta(days=1), hour=20),
        sprint_id=house_now.id,
        estimate_minutes=20,
        remaining_minutes=20,
        labels=("safety",),
    )
    gutters = issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Clear the gutters",
        description="Leaves from the maple are sitting in the front gutter.",
        definition_of_done="Water runs to the downspout instead of over the edge.",
        location="Front eaves",
        priority=IssuePriority.P3,
        parent_id=epic.id,
        reporter_id=avery.id,
        assignee_id=blake.id,
        start_at=_at(monday + timedelta(days=14), hour=8),
        due_at=_at(monday + timedelta(days=16), hour=17),
        sprint_id=house_next.id,
        estimate_minutes=180,
        remaining_minutes=180,
        labels=("outdoor",),
    )
    fascia = issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Paint the fascia",
        description="The board under the front gutter is bare where the paint peeled.",
        definition_of_done="The fascia has two coats and the edges are sealed.",
        location="Front eaves",
        priority=IssuePriority.P4,
        parent_id=epic.id,
        reporter_id=blake.id,
        assignee_id=owner.id,
        start_at=_at(monday + timedelta(days=17), hour=8),
        due_at=_at(monday + timedelta(days=20), hour=17),
        sprint_id=house_next.id,
        estimate_minutes=300,
        remaining_minutes=300,
        planned_value_cents=15000,
    )
    dependency_service.create_dependency(
        session,
        gutters.id,
        fascia.id,
        DependencyKind.BLOCKS,
    )
    issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Sort the hall closet",
        description="Coats and bags are piled on the floor.",
        definition_of_done="The floor is clear and the shelf holds what is left.",
        location="Hall closet",
        priority=IssuePriority.P5,
        reporter_id=casey.id,
        assignee_id=casey.id,
        labels=("indoor",),
    )
    issue_service.create_issue(
        session,
        house.id,
        IssueType.STORY,
        "Repaint the spare room",
        description="The color was a temporary choice and it has not worn well.",
        definition_of_done="The walls have the agreed color and the floor is covered.",
        location="Spare room",
        status=IssueStatus.CANCELLED,
        priority=IssuePriority.P5,
        reporter_id=avery.id,
        assignee_id=avery.id,
    )

    issue_service.create_issue(
        session,
        campaign.id,
        IssueType.STORY,
        "Review the campaign brief",
        description="Check the audience, the offer, and the success measure.",
        definition_of_done="The brief is approved and the open questions are listed.",
        location="Marketing desk",
        status=IssueStatus.IN_PROGRESS,
        priority=IssuePriority.P2,
        reporter_id=owner.id,
        assignee_id=owner.id,
        start_at=_at(today),
        due_at=_at(today + timedelta(days=2), hour=15),
        sprint_id=campaign_now.id,
        estimate_minutes=180,
        remaining_minutes=120,
        spent_minutes=40,
        labels=("launch",),
    )
    issue_service.create_issue(
        session,
        campaign.id,
        IssueType.STORY,
        "Book the launch ads",
        description="Reserve the placements named in the media plan.",
        definition_of_done="The ads are booked and the start dates are confirmed.",
        location="Ad platform",
        priority=IssuePriority.P3,
        reporter_id=blake.id,
        assignee_id=avery.id,
        estimate_minutes=30,
        remaining_minutes=30,
        labels=("ads",),
    )

    comment_service.create_comment(
        session,
        porch.id,
        "The switch plate is cracked too. I can bring one from the shop.",
        author_id=blake.id,
    )
    comment_service.create_comment(
        session,
        porch.id,
        "Use the warm bulb, not the daylight one.",
        author_id=avery.id,
    )

    series_service.create_series(
        session,
        house.id,
        title="Take out the trash",
        type=IssueType.STORY,
        spawn_mode=SeriesSpawnMode.CALENDAR,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        freq=RecurrenceFreq.WEEKLY,
        starts_on=today - timedelta(days=7),
        description="Bins go to the curb the night before pickup.",
        priority=IssuePriority.P4,
        occurrence_count=4,
        look_ahead_n=2,
        assignee_id=owner.id,
        reporter_id=avery.id,
        due_offset_days=0,
        due_minute_of_day=18 * 60,
        labels=("indoor",),
        today=today,
    )
    series_service.create_series(
        session,
        campaign.id,
        title="Send the stakeholder update",
        type=IssueType.STORY,
        spawn_mode=SeriesSpawnMode.CALENDAR,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        freq=RecurrenceFreq.MONTHLY,
        starts_on=today.replace(day=1),
        description="Summarize spend, reach, and what changes next month.",
        priority=IssuePriority.P3,
        month_day=min(today.day, 28),
        occurrence_count=3,
        look_ahead_n=1,
        assignee_id=blake.id,
        reporter_id=owner.id,
        due_offset_days=0,
        due_minute_of_day=10 * 60,
        labels=("launch",),
        today=today,
    )


def _count(session: Session, model: type[Issue] | type[Series] | type[Sprint]) -> int:
    total = session.scalar(select(func.count()).select_from(model))
    return int(total or 0)


def _at(day: date, hour: int = 9) -> datetime:
    return datetime(day.year, day.month, day.day, hour, 0, tzinfo=UTC)


def _remove_sqlite(path: Path) -> None:
    for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
        try:
            candidate.unlink(missing_ok=True)
        except OSError as exc:
            raise SampleDatabaseError(
                f"Could not replace {path}. Close anything using that database "
                "and try again."
            ) from exc
