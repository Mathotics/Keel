import uuid
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from keel.db import engine as engine_module
from keel.db.base import Base
from keel.db.engine import (
    create_db_engine,
    create_session_factory,
    database_file,
    ensure_database_directory,
    take_write_lock,
)
from keel.domain.errors import DomainError, NotFoundError


def test_database_file_reads_a_sqlite_path(tmp_path: Path) -> None:
    target = tmp_path / "keel.db"
    assert database_file(f"sqlite+pysqlite:///{target.as_posix()}") == target


def test_database_file_is_none_for_memory_and_other_engines() -> None:
    assert database_file("sqlite://") is None
    assert database_file("sqlite+pysqlite:///:memory:") is None
    assert (
        database_file(
            "sqlite+pysqlite:///file:keeltest?mode=memory&cache=shared&uri=true"
        )
        is None
    )
    assert database_file("postgresql://localhost/keel") is None


def test_ensure_database_directory_creates_missing_parents(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "deeper" / "keel.db"
    ensure_database_directory(f"sqlite+pysqlite:///{target.as_posix()}")
    assert target.parent.is_dir()


def test_ensure_database_directory_ignores_memory_urls() -> None:
    ensure_database_directory("sqlite://")
    ensure_database_directory(
        "sqlite+pysqlite:///file:keeltest?mode=memory&cache=shared&uri=true"
    )


def test_a_second_engine_sees_a_shared_memory_schema() -> None:
    url = f"sqlite+pysqlite:///file:keel{uuid.uuid4().hex}?mode=memory&cache=shared&uri=true"
    first = create_db_engine(url)
    held = first.connect()
    Base.metadata.create_all(held)
    held.commit()
    second = create_db_engine(url)
    try:
        with second.connect() as connection:
            assert connection.execute(
                text("SELECT count(*) FROM sqlite_master WHERE type='table'")
            ).scalar_one()
    finally:
        held.close()
        first.dispose()
        second.dispose()


def test_connections_enforce_foreign_keys(engine: Engine) -> None:
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA busy_timeout")).scalar() == 5000


def test_file_databases_use_wal(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KEEL_FAST_SQLITE", raising=False)
    url = f"sqlite+pysqlite:///{(tmp_path / 'wal.db').as_posix()}"
    engine = create_db_engine(url)
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA synchronous")).scalar() == 1
    engine.dispose()


def test_session_factory_round_trips_a_model(tmp_path: Path) -> None:
    url = f"sqlite+pysqlite:///{(tmp_path / 'roundtrip.db').as_posix()}"
    engine = create_db_engine(url)
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as session:
        _insert_user(session, "Ada")
        session.commit()
    with factory() as session:
        assert _names(session) == ["Ada"]
    engine.dispose()


def _insert_user(session: Session, name: str) -> None:
    from keel.db.models import User

    session.add(User(display_name=name, username=name))


def _names(session: Session) -> list[str]:
    from sqlalchemy import select

    from keel.db.models import User

    return list(session.scalars(select(User.display_name)))


def test_domain_error_carries_a_code_and_context() -> None:
    class Refused(DomainError):
        code = "test.refused"

    error = Refused("No.", subject="thing")
    assert error.status_code == 409
    assert error.as_detail() == {
        "code": "test.refused",
        "message": "No.",
        "context": {"subject": "thing"},
    }


def test_not_found_error_keeps_its_message() -> None:
    assert NotFoundError("gone").message == "gone"


def test_a_reading_transaction_leaves_the_write_lock_free(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(engine_module, "BUSY_TIMEOUT_MS", 200)
    factory = _file_factory(tmp_path)
    with factory() as reader, factory() as writer:
        assert _names(reader) == []
        _insert_user(writer, "Ada")
        writer.commit()
        assert reader.in_transaction()


def test_a_write_lock_holds_a_second_writer_off(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(engine_module, "BUSY_TIMEOUT_MS", 200)
    factory = _file_factory(tmp_path)
    with factory() as first, factory() as second:
        take_write_lock(first)
        assert _names(first) == []
        _insert_user(second, "Ada")
        with pytest.raises(OperationalError, match="database is locked"):
            second.commit()


@pytest.mark.parametrize(
    ("method", "locked"),
    [
        ("GET", False),
        ("HEAD", False),
        ("POST", True),
        ("PATCH", True),
        ("DELETE", True),
    ],
)
def test_session_dependency_locks_only_for_writing_methods(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    locked: bool,
) -> None:
    from unittest.mock import MagicMock

    from keel.db.session import get_session

    monkeypatch.setattr(engine_module, "BUSY_TIMEOUT_MS", 200)
    factory = _file_factory(tmp_path)
    request = MagicMock()
    request.method = method
    request.app.state.session_factory = factory
    generator = get_session(request)
    session = next(generator)
    assert _names(session) == []
    with factory() as other:
        _insert_user(other, "Ada")
        if locked:
            with pytest.raises(OperationalError, match="database is locked"):
                other.commit()
        else:
            other.commit()
    generator.close()


def _file_factory(tmp_path: Path) -> sessionmaker[Session]:
    url = f"sqlite+pysqlite:///{(tmp_path / 'locks.db').as_posix()}"
    engine = create_db_engine(url)
    Base.metadata.create_all(engine)
    return create_session_factory(engine)


def test_session_dependency_rolls_back_on_failure(tmp_path: Path) -> None:
    from unittest.mock import MagicMock

    from keel.db.session import get_session

    url = f"sqlite+pysqlite:///{(tmp_path / 'rollback.db').as_posix()}"
    engine = create_db_engine(url)
    Base.metadata.create_all(engine)
    request = MagicMock()
    request.app.state.session_factory = create_session_factory(engine)

    generator = get_session(request)
    session = next(generator)
    _insert_user(session, "Ada")
    with pytest.raises(RuntimeError):
        generator.throw(RuntimeError("boom"))

    with create_session_factory(engine)() as fresh:
        assert _names(fresh) == []
    engine.dispose()
