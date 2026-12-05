from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from keel import cli
from keel.db.engine import (
    create_db_engine,
    create_session_factory,
    ensure_database_directory,
)
from keel.db.models import (
    Comment,
    Dependency,
    Issue,
    IssueHistory,
    Series,
    Sprint,
    User,
)
from keel.db.revision import alembic_config, upgrade_to_head
from keel.domain.access import RoleCode
from keel.domain.enums import DependencyKind, IssueStatus, RecurrenceFreq, SprintState
from keel.services import access as access_service
from keel.services import users as user_service
from keel.services.passwords import verify_password
from keel.services.sample import SampleDatabaseError, load_sample, worktree_sample_path
from keel.settings import KeelSettings


def _session_for(url: str) -> tuple[Engine, Session]:
    upgrade_to_head(alembic_config(url))
    engine = create_db_engine(url)
    session = create_session_factory(engine)()
    return engine, session


def test_load_sample_looks_like_a_used_tracker(tmp_path: Path) -> None:
    url = f"sqlite+pysqlite:///{(tmp_path / 'sample.db').as_posix()}"
    ensure_database_directory(url)
    engine, session = _session_for(url)
    try:
        load_sample(session)
        session.commit()

        keel = user_service.find_by_username(session, "keel")
        avery = user_service.find_by_username(session, "avery")
        blake = user_service.find_by_username(session, "blake")
        casey = user_service.find_by_username(session, "casey")
        assert keel is not None and avery is not None
        assert blake is not None and casey is not None
        assert verify_password(keel.password_hash or "", "keel")
        assert RoleCode.OWNER in access_service.global_roles(session, keel.id)
        assert access_service.project_role(
            session, avery.id, _project_id(session, "HOUSE")
        ) is (RoleCode.PROJECT_OWNER)
        assert access_service.project_role(
            session, blake.id, _project_id(session, "HOUSE")
        ) is (RoleCode.CONTRIBUTOR)
        assert access_service.project_role(
            session, blake.id, _project_id(session, "CAMP")
        ) is (RoleCode.VIEWER)
        assert access_service.project_role(
            session, casey.id, _project_id(session, "HOUSE")
        ) is (RoleCode.VIEWER)
        assert (
            access_service.project_role(session, casey.id, _project_id(session, "CAMP"))
            is None
        )

        states = set(session.scalars(select(Sprint.state)).all())
        assert SprintState.ACTIVE in states
        assert SprintState.COMPLETED in states
        assert SprintState.PLANNED in states
        assert (
            session.scalars(select(Issue).where(Issue.sprint_id.is_(None))).first()
            is not None
        )

        statuses = set(session.scalars(select(Issue.status)).all())
        assert IssueStatus.IN_PROGRESS in statuses
        assert IssueStatus.BLOCKED in statuses
        assert IssueStatus.DONE in statuses
        assert IssueStatus.CANCELLED in statuses

        locations = {
            row for row in session.scalars(select(Issue.location)).all() if row
        }
        estimates = {
            row for row in session.scalars(select(Issue.estimate_minutes)).all() if row
        }
        assert len(locations) > 1
        assert len(estimates) > 1

        authors = set(session.scalars(select(Comment.author_id)).all())
        assert len(authors) > 1
        assert session.scalars(select(IssueHistory.id)).first() is not None
        assert (
            session.scalars(
                select(Dependency).where(Dependency.kind == DependencyKind.BLOCKS)
            ).first()
            is not None
        )
        freqs = set(session.scalars(select(Series.freq)).all())
        assert RecurrenceFreq.WEEKLY in freqs
        assert RecurrenceFreq.MONTHLY in freqs
        assert session.scalar(select(func.count()).select_from(User)) == 4
    finally:
        session.close()
        engine.dispose()


def test_sample_path_rejects_any_other_database(tmp_path: Path) -> None:
    shared = tmp_path / "shared.db"
    url = f"sqlite+pysqlite:///{shared.as_posix()}"
    with pytest.raises(SampleDatabaseError):
        worktree_sample_path(tmp_path, url)


def test_sample_without_yes_leaves_the_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = _point_at_worktree(tmp_path, monkeypatch)
    database.write_bytes(b"keep")
    assert cli.main(["db", "sample"]) == 1
    assert database.read_bytes() == b"keep"


def test_sample_yes_refuses_a_database_outside_the_worktree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    shared = tmp_path / "shared.db"
    shared.write_bytes(b"keep")
    settings = KeelSettings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{shared.as_posix()}",
    )
    monkeypatch.setattr("keel.cli.get_settings", lambda: settings)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["db", "sample", "--yes"]) == 1
    assert shared.read_bytes() == b"keep"
    assert "only replaces the worktree database" in capsys.readouterr().err


def test_sample_yes_loads_the_worktree_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database = _point_at_worktree(tmp_path, monkeypatch)
    database.write_bytes(b"old")
    assert cli.main(["db", "sample", "--yes"]) == 0
    assert "Sign in as keel / keel." in capsys.readouterr().out
    engine = create_db_engine(f"sqlite+pysqlite:///{database.as_posix()}")
    try:
        with create_session_factory(engine)() as session:
            assert user_service.find_by_username(session, "keel") is not None
            assert user_service.find_by_username(session, "avery") is not None
    finally:
        engine.dispose()


def _project_id(session: Session, key: str) -> int:
    from keel.db.models import Project

    project_id = session.scalar(select(Project.id).where(Project.key == key))
    assert project_id is not None
    return int(project_id)


def _point_at_worktree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    worktree = tmp_path / "worktree"
    local = worktree / ".local"
    local.mkdir(parents=True)
    database = local / "keel.db"
    settings = KeelSettings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{database.as_posix()}",
    )
    monkeypatch.setattr("keel.cli.get_settings", lambda: settings)
    monkeypatch.chdir(worktree)
    return database
