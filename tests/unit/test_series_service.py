import threading
from datetime import date
from pathlib import Path
from typing import Self

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from keel.db.base import Base
from keel.db.engine import create_db_engine, create_session_factory
from keel.db.models import Issue, Project, Series
from keel.domain.enums import (
    INITIAL_PRIORITY,
    EditScope,
    IssuePriority,
    IssueStatus,
    IssueType,
    RecurrenceFreq,
    SeriesSpawnMode,
    SeriesSprintBasis,
    SeriesState,
)
from keel.domain.errors import (
    InvalidIssueError,
    InvalidSeriesError,
    NotFoundError,
    SeriesStoppedError,
)
from keel.services import issues as issue_service
from keel.services import labels as label_service
from keel.services import projects as project_service
from keel.services import series as series_service
from keel.services import sprints as sprint_service
from keel.services.issues import IssueFilters


def _project(session: Session) -> Project:
    return project_service.create_project(session, "HOME", "Home")


def _freeze_series_today(monkeypatch: pytest.MonkeyPatch, day: date) -> None:
    """Pin `date.today()` inside the series service.

    Deleting an occurrence advances the series with the wall clock. These
    tests describe 14 Sep 2026 and must not spawn the next Monday once the
    real day moves past it.
    """

    class FrozenDate(date):
        @classmethod
        def today(cls) -> Self:
            return cls(day.year, day.month, day.day)

    monkeypatch.setattr(series_service, "date", FrozenDate)


def _weekly(
    session: Session,
    project: Project,
    **kwargs: object,
) -> Series:
    payload: dict[str, object] = {
        "title": "Take out trash",
        "type": IssueType.STORY,
        "spawn_mode": SeriesSpawnMode.CALENDAR,
        "sprint_basis": SeriesSprintBasis.DUE_ON,
        "freq": RecurrenceFreq.WEEKLY,
        "starts_on": date(2026, 9, 14),
        "weekdays": (0,),
        "look_ahead_n": 1,
        "today": date(2026, 9, 12),
    }
    payload.update(kwargs)
    return series_service.create_series(session, project.id, **payload)  # type: ignore[arg-type]


def test_calendar_mode_spawns_into_an_overlapping_sprint(
    session: Session,
) -> None:
    project = _project(session)
    sprint = sprint_service.create_sprint(
        session,
        project.id,
        name="12–18 Sep",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 18),
    )
    sprint_service.start_sprint(session, sprint.id)
    series = _weekly(session, project)
    copies = issue_service.list_issues(session, project.id)
    in_sprint = [issue for issue in copies if issue.sprint_id == sprint.id]
    unscheduled = [
        issue
        for issue in copies
        if issue.series_id == series.id and issue.sprint_id is None
    ]
    assert len(in_sprint) == 1
    assert in_sprint[0].occurrence_on == date(2026, 9, 14)
    assert len(unscheduled) == 1
    assert unscheduled[0].occurrence_on == date(2026, 9, 21)
    series_service.advance_series(session, series.id, date(2026, 9, 12))
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    assert len(copies) == 2


def test_created_on_does_not_fill_the_current_sprint_with_future_cycles(
    session: Session,
) -> None:
    project = _project(session)
    sprint = sprint_service.create_sprint(
        session,
        project.id,
        name="This week",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 18),
    )
    sprint_service.start_sprint(session, sprint.id)
    _weekly(
        session,
        project,
        sprint_basis=SeriesSprintBasis.CREATED_ON,
        today=date(2026, 9, 12),
    )
    assert issue_service.list_issues(session, project.id) == []
    series_service.advance_all(session, date(2026, 9, 14))
    copies = issue_service.list_issues(session, project.id)
    assert len(copies) == 1
    assert copies[0].occurrence_on == date(2026, 9, 14)
    assert copies[0].sprint_id == sprint.id


def test_after_closed_skips_missed_cycles_and_does_not_stack(
    session: Session,
) -> None:
    project = _project(session)
    series = series_service.create_series(
        session,
        project.id,
        title="Pay bills",
        type=IssueType.STORY,
        spawn_mode=SeriesSpawnMode.AFTER_CLOSED,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        freq=RecurrenceFreq.WEEKLY,
        starts_on=date(2026, 9, 7),
        weekdays=(0,),
        today=date(2026, 9, 7),
    )
    first = issue_service.list_issues(session, project.id)[0]
    assert first.series_id == series.id
    first.status = IssueStatus.CANCELLED
    session.flush()
    # Pretend three weeks passed; closing should spawn next-from-now, not backfill.
    series_service.advance_series(session, series.id, date(2026, 9, 28))
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    open_copies = [
        issue for issue in copies if issue.status is not IssueStatus.CANCELLED
    ]
    assert len(open_copies) == 1
    assert open_copies[0].occurrence_on == date(2026, 9, 28)


def test_an_unfinished_after_closed_copy_carries_without_a_second_spawn(
    session: Session,
) -> None:
    project = _project(session)
    current = sprint_service.create_sprint(
        session,
        project.id,
        name="This week",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 18),
    )
    nxt = sprint_service.create_sprint(
        session,
        project.id,
        name="Next week",
        starts_on=date(2026, 9, 19),
        ends_on=date(2026, 9, 25),
    )
    sprint_service.start_sprint(session, current.id)
    series = _weekly(
        session,
        project,
        spawn_mode=SeriesSpawnMode.AFTER_CLOSED,
        look_ahead_n=1,
        today=date(2026, 9, 14),
    )
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    assert len(copies) == 1
    sprint_service.complete_sprint(session, current.id)
    sprint_service.start_sprint(session, nxt.id)
    series_service.advance_series(session, series.id, date(2026, 9, 21))
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    assert len(copies) == 1
    assert copies[0].sprint_id == nxt.id


def test_calendar_mode_also_spawns_the_new_window_after_rollover(
    session: Session,
) -> None:
    project = _project(session)
    current = sprint_service.create_sprint(
        session,
        project.id,
        name="This week",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 18),
    )
    nxt = sprint_service.create_sprint(
        session,
        project.id,
        name="Next week",
        starts_on=date(2026, 9, 19),
        ends_on=date(2026, 9, 25),
    )
    sprint_service.start_sprint(session, current.id)
    series = _weekly(
        session,
        project,
        sprint_basis=SeriesSprintBasis.CREATED_ON,
        today=date(2026, 9, 14),
    )
    sprint_service.complete_sprint(session, current.id)
    sprint_service.start_sprint(session, nxt.id)
    series_service.advance_series(session, series.id, date(2026, 9, 21))
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    dates = {issue.occurrence_on for issue in copies}
    assert date(2026, 9, 14) in dates
    assert date(2026, 9, 21) in dates
    carried = [issue for issue in copies if issue.occurrence_on == date(2026, 9, 14)]
    born = [issue for issue in copies if issue.occurrence_on == date(2026, 9, 21)]
    assert carried[0].sprint_id == nxt.id
    assert born[0].sprint_id == nxt.id


def test_a_completed_sprint_is_not_used_for_spawn(
    session: Session,
) -> None:
    project = _project(session)
    past = sprint_service.create_sprint(
        session,
        project.id,
        name="Done week",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 18),
    )
    sprint_service.start_sprint(session, past.id)
    sprint_service.complete_sprint(session, past.id)
    series = _weekly(session, project, today=date(2026, 9, 14))
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    assert copies
    assert all(issue.sprint_id is None for issue in copies)


def test_deleting_an_occurrence_does_not_respawn_that_date(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _freeze_series_today(monkeypatch, date(2026, 9, 14))
    project = _project(session)
    series_service.create_series(
        session,
        project.id,
        title="Trash",
        type=IssueType.STORY,
        spawn_mode=SeriesSpawnMode.CALENDAR,
        sprint_basis=SeriesSprintBasis.CREATED_ON,
        freq=RecurrenceFreq.WEEKLY,
        starts_on=date(2026, 9, 14),
        weekdays=(0,),
        today=date(2026, 9, 14),
    )
    copies = issue_service.list_issues(session, project.id)
    assert len(copies) == 1
    issue_service.delete_issue(session, copies[0].id)
    series_service.advance_all(session, date(2026, 9, 14))
    assert issue_service.list_issues(session, project.id) == []


def test_pause_stops_new_copies_and_claiming_assigns_a_preview(
    session: Session,
) -> None:
    project = _project(session)
    series = _weekly(session, project)
    preview = issue_service.list_issues(
        session,
        project.id,
        IssueFilters(unscheduled=True),
    )[0]
    series_service.set_state(session, series.id, SeriesState.PAUSED)
    before = len(issue_service.list_issues(session, project.id))
    series_service.advance_series(session, series.id, date(2026, 9, 21))
    assert len(issue_service.list_issues(session, project.id)) == before
    sprint = sprint_service.create_sprint(
        session,
        project.id,
        name="This week",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 18),
    )
    sprint_service.start_sprint(session, sprint.id)
    series_service.set_state(
        session,
        series.id,
        SeriesState.ACTIVE,
        today=date(2026, 9, 12),
    )
    session.refresh(preview)
    assert preview.sprint_id == sprint.id


def test_delete_leaves_existing_issues_and_a_former_note(
    session: Session,
) -> None:
    project = _project(session)
    series = _weekly(session, project)
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    assert copies
    with pytest.raises(SeriesStoppedError):
        series_service.set_state(session, series.id, SeriesState.STOPPED)
    series_service.set_state(session, series.id, SeriesState.PAUSED)
    series_id = series.id
    series_service.delete_series(session, series_id)
    remaining = issue_service.list_issues(session, project.id)
    assert len(remaining) == len(copies)
    for issue in remaining:
        assert issue.series_id is None
        assert issue.status is IssueStatus.TODO
        assert issue.former_series_title == "Take out trash"
        assert issue.former_series_cadence == "Weekly on Mon"
    assert series_service.list_series(session, project.id) == []
    with pytest.raises(NotFoundError):
        series_service.get_series(session, series_id)


def test_leftover_stopped_series_are_treated_as_deleted(
    session: Session,
) -> None:
    project = _project(session)
    series = _weekly(session, project)
    copies = issue_service.list_issues(session, project.id)
    seed = copies[0]
    series_id = series.id
    series.state = SeriesState.STOPPED
    session.flush()
    assert series_service.attached_series(session, seed) is None
    session.refresh(seed)
    assert seed.series_id is None
    assert seed.former_series_title == "Take out trash"
    assert seed.former_series_cadence == "Weekly on Mon"
    assert series_service.attached_series(session, seed) is None
    with pytest.raises(NotFoundError):
        series_service.get_series(session, series_id)
    leftover = _weekly(session, project, title="Old chore")
    leftover_id = leftover.id
    leftover.state = SeriesState.STOPPED
    session.flush()
    with pytest.raises(NotFoundError):
        series_service.get_series(session, leftover_id)
    assert series_service.list_series(session, project.id) == []


def test_outlook_scopes_change_this_copy_or_the_recipe(
    session: Session,
) -> None:
    project = _project(session)
    series = _weekly(session, project, look_ahead_n=2)
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    copies.sort(key=lambda issue: issue.occurrence_on or date.min)
    first, second = copies[0], copies[1]
    series_service.apply_occurrence_edit(
        session,
        first.id,
        EditScope.THIS,
        title="Only this week",
    )
    session.refresh(series)
    session.refresh(second)
    assert first.title == "Only this week"
    assert series.title == "Take out trash"
    assert second.title == "Take out trash"
    series_service.apply_occurrence_edit(
        session,
        second.id,
        EditScope.FUTURE,
        title="From here on",
    )
    session.refresh(series)
    session.refresh(first)
    session.refresh(second)
    assert series.title == "From here on"
    assert first.title == "Only this week"
    assert second.title == "From here on"
    series_service.apply_occurrence_edit(
        session,
        first.id,
        EditScope.SERIES,
        title="Whole series",
    )
    session.refresh(series)
    session.refresh(first)
    session.refresh(second)
    assert series.title == "Whole series"
    assert first.title == "Whole series"
    assert second.title == "Whole series"


def test_closing_an_ended_after_closed_series_does_not_spawn(
    session: Session,
) -> None:
    project = _project(session)
    series = series_service.create_series(
        session,
        project.id,
        title="Once",
        type=IssueType.STORY,
        spawn_mode=SeriesSpawnMode.AFTER_CLOSED,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        freq=RecurrenceFreq.DAILY,
        starts_on=date(2026, 9, 12),
        occurrence_count=1,
        today=date(2026, 9, 12),
    )
    issue = issue_service.list_issues(session, project.id)[0]
    issue_service.update_issue(session, issue.id, status=IssueStatus.DONE)
    copies = [
        row
        for row in issue_service.list_issues(session, project.id)
        if row.series_id == series.id
    ]
    assert len(copies) == 1


def test_seed_must_be_a_plain_issue_in_the_same_project(
    session: Session,
) -> None:
    home = _project(session)
    other = project_service.create_project(session, "WORK", "Work")
    foreign = issue_service.create_issue(
        session,
        other.id,
        type=IssueType.STORY,
        title="Elsewhere",
    )
    local = issue_service.create_issue(
        session,
        home.id,
        type=IssueType.STORY,
        title="Pay bills",
    )
    with pytest.raises(InvalidSeriesError):
        series_service.create_series(
            session,
            home.id,
            title="Pay bills",
            type=IssueType.STORY,
            spawn_mode=SeriesSpawnMode.AFTER_CLOSED,
            sprint_basis=SeriesSprintBasis.DUE_ON,
            freq=RecurrenceFreq.MONTHLY,
            starts_on=date(2026, 9, 1),
            month_day=1,
            seed_issue_id=foreign.id,
            today=date(2026, 9, 12),
        )
    series_service.create_series(
        session,
        home.id,
        title="Pay bills",
        type=IssueType.STORY,
        spawn_mode=SeriesSpawnMode.AFTER_CLOSED,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        freq=RecurrenceFreq.MONTHLY,
        starts_on=date(2026, 9, 1),
        month_day=1,
        seed_issue_id=local.id,
        today=date(2026, 9, 12),
    )
    with pytest.raises(InvalidSeriesError):
        series_service.create_series(
            session,
            home.id,
            title="Again",
            type=IssueType.STORY,
            spawn_mode=SeriesSpawnMode.CALENDAR,
            sprint_basis=SeriesSprintBasis.DUE_ON,
            freq=RecurrenceFreq.WEEKLY,
            starts_on=date(2026, 9, 14),
            seed_issue_id=local.id,
            today=date(2026, 9, 12),
        )


def test_series_validation_and_missing_rows(session: Session) -> None:
    project = _project(session)
    with pytest.raises(NotFoundError):
        series_service.get_series(session, 404)
    with pytest.raises(InvalidSeriesError):
        _weekly(session, project, title="  ")
    with pytest.raises(InvalidSeriesError):
        _weekly(session, project, look_ahead_n=0)
    issue = issue_service.create_issue(
        session,
        project.id,
        type=IssueType.STORY,
        title="One-off",
    )
    issue_service.update_issue(session, issue.id, status=IssueStatus.IN_PROGRESS)
    with pytest.raises(InvalidSeriesError):
        series_service.apply_occurrence_edit(
            session,
            issue.id,
            EditScope.THIS,
            title="Nope",
        )


def test_deleting_the_same_occurrence_twice_is_idempotent(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _freeze_series_today(monkeypatch, date(2026, 9, 14))
    project = _project(session)
    series = _weekly(
        session,
        project,
        sprint_basis=SeriesSprintBasis.CREATED_ON,
        today=date(2026, 9, 14),
    )
    copy = issue_service.list_issues(session, project.id)[0]
    occurrence = copy.occurrence_on
    assert occurrence is not None
    issue_service.delete_issue(session, copy.id)
    series_service.after_issue_deleted(
        session, series.id, occurrence, date(2026, 9, 14)
    )
    assert issue_service.list_issues(session, project.id) == []


def test_spawned_copies_get_start_and_due_from_offsets(
    session: Session,
) -> None:
    from datetime import datetime

    project = _project(session)
    series = _weekly(
        session,
        project,
        start_offset_days=1,
        start_minute_of_day=9 * 60,
        due_offset_days=0,
        due_minute_of_day=17 * 60,
        sprint_basis=SeriesSprintBasis.CREATED_ON,
        today=date(2026, 9, 14),
    )
    copy = next(
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    )
    assert copy.occurrence_on == date(2026, 9, 14)
    assert copy.start_at == datetime(2026, 9, 13, 9, 0)
    assert copy.due_at == datetime(2026, 9, 14, 17, 0)


def test_start_sprint_basis_uses_the_start_calendar_date(
    session: Session,
) -> None:
    project = _project(session)
    sprint = sprint_service.create_sprint(
        session,
        project.id,
        name="Early window",
        starts_on=date(2026, 9, 12),
        ends_on=date(2026, 9, 13),
    )
    sprint_service.start_sprint(session, sprint.id)
    series = _weekly(
        session,
        project,
        start_offset_days=1,
        start_minute_of_day=9 * 60,
        due_offset_days=0,
        due_minute_of_day=17 * 60,
        sprint_basis=SeriesSprintBasis.START_ON,
        look_ahead_n=1,
        today=date(2026, 9, 12),
    )
    in_sprint = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id and issue.sprint_id == sprint.id
    ]
    assert len(in_sprint) == 1
    assert in_sprint[0].occurrence_on == date(2026, 9, 14)
    assert in_sprint[0].start_at is not None
    assert in_sprint[0].start_at.date() == date(2026, 9, 13)


def test_outlook_scopes_rewrite_open_copy_dates(
    session: Session,
) -> None:
    from datetime import datetime

    project = _project(session)
    series = _weekly(session, project, look_ahead_n=2)
    copies = sorted(
        [
            issue
            for issue in issue_service.list_issues(session, project.id)
            if issue.series_id == series.id
        ],
        key=lambda issue: issue.occurrence_on or date.min,
    )
    first, second = copies[0], copies[1]
    series_service.apply_occurrence_edit(
        session,
        first.id,
        EditScope.THIS,
        start_at=datetime(2026, 9, 13, 8, 0),
        due_at=datetime(2026, 9, 14, 18, 0),
    )
    session.refresh(second)
    session.refresh(series)
    assert first.start_at == datetime(2026, 9, 13, 8, 0)
    assert series.start_offset_days == 0
    assert second.start_at == datetime(2026, 9, 21, 0, 0)
    series_service.apply_occurrence_edit(
        session,
        second.id,
        EditScope.FUTURE,
        start_at=datetime(2026, 9, 20, 9, 0),
        due_at=datetime(2026, 9, 21, 17, 0),
    )
    session.refresh(series)
    session.refresh(first)
    session.refresh(second)
    assert series.start_offset_days == 1
    assert series.start_minute_of_day == 9 * 60
    assert series.due_minute_of_day == 17 * 60
    assert first.start_at == datetime(2026, 9, 13, 8, 0)
    assert second.start_at == datetime(2026, 9, 20, 9, 0)
    assert second.due_at == datetime(2026, 9, 21, 17, 0)


def test_a_recipe_can_omit_start_and_due(session: Session) -> None:
    project = _project(session)
    series = _weekly(
        session,
        project,
        start_offset_days=None,
        start_minute_of_day=None,
        due_offset_days=None,
        due_minute_of_day=None,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        today=date(2026, 9, 14),
    )
    copy = next(
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    )
    assert series.start_offset_days is None
    assert series.due_offset_days is None
    assert copy.start_at is None
    assert copy.due_at is None
    assert copy.occurrence_on == date(2026, 9, 14)


def test_clearing_recipe_dates_clears_open_copies(session: Session) -> None:
    project = _project(session)
    series = _weekly(session, project, look_ahead_n=1, today=date(2026, 9, 14))
    copy = next(
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    )
    assert copy.start_at is not None
    assert copy.due_at is not None
    series_service.update_series(
        session,
        series.id,
        start_offset_days=None,
        start_minute_of_day=None,
        due_offset_days=None,
        due_minute_of_day=None,
    )
    session.refresh(copy)
    session.refresh(series)
    assert series.start_offset_days is None
    assert series.due_minute_of_day is None
    assert copy.start_at is None
    assert copy.due_at is None


def test_a_due_without_a_start_does_not_invent_a_start(session: Session) -> None:
    from datetime import datetime

    project = _project(session)
    series = _weekly(
        session,
        project,
        start_offset_days=None,
        start_minute_of_day=None,
        due_offset_days=0,
        due_minute_of_day=17 * 60,
        sprint_basis=SeriesSprintBasis.DUE_ON,
        today=date(2026, 9, 14),
    )
    copy = next(
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    )
    assert copy.start_at is None
    assert copy.due_at == datetime(2026, 9, 14, 17, 0)


def test_spawned_copies_inherit_series_priority(session: Session) -> None:
    project = _project(session)
    series = _weekly(
        session,
        project,
        priority=IssuePriority.P1,
        sprint_basis=SeriesSprintBasis.CREATED_ON,
        today=date(2026, 9, 14),
    )
    copies = [
        issue
        for issue in issue_service.list_issues(session, project.id)
        if issue.series_id == series.id
    ]
    assert copies
    assert series.priority is IssuePriority.P1
    assert {issue.priority for issue in copies} == {IssuePriority.P1}


def test_outlook_scopes_rewrite_open_copy_priority(session: Session) -> None:
    project = _project(session)
    series = _weekly(session, project, look_ahead_n=2)
    copies = sorted(
        [
            issue
            for issue in issue_service.list_issues(session, project.id)
            if issue.series_id == series.id
        ],
        key=lambda issue: issue.occurrence_on or date.min,
    )
    first, second = copies[0], copies[1]
    series_service.apply_occurrence_edit(
        session,
        first.id,
        EditScope.THIS,
        priority=IssuePriority.P1,
    )
    session.refresh(second)
    session.refresh(series)
    recipe_after_this = series.priority
    first_after_this = first.priority
    second_after_this = second.priority
    assert first_after_this is IssuePriority.P1
    assert recipe_after_this is INITIAL_PRIORITY
    assert second_after_this is INITIAL_PRIORITY
    series_service.apply_occurrence_edit(
        session,
        second.id,
        EditScope.FUTURE,
        priority=IssuePriority.P2,
    )
    session.refresh(series)
    session.refresh(first)
    session.refresh(second)
    assert series.priority is IssuePriority.P2
    assert first.priority is IssuePriority.P1
    assert second.priority is IssuePriority.P2


def _copies(session: Session, project_id: int, series_id: int) -> list[Issue]:
    return sorted(
        [
            issue
            for issue in issue_service.list_issues(session, project_id)
            if issue.series_id == series_id
        ],
        key=lambda issue: (issue.occurrence_on or date.min, issue.id),
    )


def test_spawned_copies_take_recipe_labels(session: Session) -> None:
    project = _project(session)
    series = _weekly(session, project, labels=["Urgent", "plumbing"])
    assert label_service.names_for_series(session, series.id) == ["plumbing", "urgent"]
    copies = _copies(session, project.id, series.id)
    assert copies
    assert label_service.names_for_issue(session, copies[0].id) == [
        "plumbing",
        "urgent",
    ]


def test_saving_the_recipe_does_not_relabel_existing_copies(session: Session) -> None:
    project = _project(session)
    series = _weekly(session, project, labels=["urgent"])
    first = _copies(session, project.id, series.id)[0]
    series_service.update_series(
        session,
        series.id,
        labels=["later"],
        look_ahead_n=2,
    )
    assert label_service.names_for_issue(session, first.id) == ["urgent"]
    newer = [
        issue
        for issue in _copies(session, project.id, series.id)
        if issue.id != first.id
    ]
    assert newer
    assert label_service.names_for_issue(session, newer[0].id) == ["later"]


def test_making_an_issue_repeating_copies_its_labels(session: Session) -> None:
    project = _project(session)
    issue = issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Trash",
    )
    label_service.set_issue_labels(session, issue.id, ["chores"])
    series = _weekly(session, project, seed_issue_id=issue.id)
    assert label_service.names_for_series(session, series.id) == ["chores"]
    assert label_service.names_for_issue(session, issue.id) == ["chores"]


def test_outlook_scopes_rewrite_open_copy_labels(session: Session) -> None:
    project = _project(session)
    series = _weekly(session, project, labels=["shared"], look_ahead_n=2)
    first, second = _copies(session, project.id, series.id)[:2]
    series_service.apply_occurrence_edit(
        session,
        first.id,
        EditScope.THIS,
        labels=["solo"],
    )
    assert label_service.names_for_issue(session, first.id) == ["solo"]
    assert label_service.names_for_series(session, series.id) == ["shared"]
    assert label_service.names_for_issue(session, second.id) == ["shared"]
    series_service.apply_occurrence_edit(
        session,
        second.id,
        EditScope.FUTURE,
        labels=["next"],
    )
    assert label_service.names_for_series(session, series.id) == ["next"]
    assert label_service.names_for_issue(session, first.id) == ["solo"]
    assert label_service.names_for_issue(session, second.id) == ["next"]


def test_an_illegal_recipe_label_is_refused(session: Session) -> None:
    project = _project(session)
    with pytest.raises(InvalidIssueError):
        _weekly(session, project, labels=["!!!"])


def test_two_catch_ups_spawn_one_occurrence(tmp_path: Path) -> None:
    url = f"sqlite+pysqlite:///{(tmp_path / 'race.db').as_posix()}"
    engine = create_db_engine(url)
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as session:
        project = project_service.create_project(session, "HOME", "Home")
        series = _weekly(
            session,
            project,
            sprint_basis=SeriesSprintBasis.CREATED_ON,
            today=date(2026, 9, 1),
        )
        session.commit()
        series_id = series.id
    barrier = threading.Barrier(2)
    failures: list[BaseException] = []

    def catch_up() -> None:
        try:
            with factory() as session:
                barrier.wait(timeout=5)
                series_service.advance_series(session, series_id, date(2026, 9, 14))
                session.commit()
        except BaseException as exc:
            failures.append(exc)

    threads = [threading.Thread(target=catch_up) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert failures == []
    with factory() as session:
        roots = session.scalars(
            select(Issue).where(
                Issue.series_id == series_id,
                Issue.series_item_id.is_(None),
            ),
        ).all()
    engine.dispose()
    assert len(roots) == 1
    assert roots[0].occurrence_on == date(2026, 9, 14)
