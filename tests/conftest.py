import os

os.environ.setdefault("KEEL_FAST_PASSWORD_HASH", "1")
os.environ.setdefault("KEEL_FAST_SQLITE", "1")

import uuid
from collections.abc import Iterator

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from keel.app import create_app
from keel.db.base import Base
from keel.db.engine import create_db_engine, create_session_factory
from keel.services.access import seed_catalog
from keel.settings import KeelSettings

TEST_LAYERS = ("unit", "integration", "system")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        parts = set(item.path.parts)
        for layer in TEST_LAYERS:
            if layer in parts:
                item.add_marker(getattr(pytest.mark, layer))
                break


def _memory_settings() -> KeelSettings:
    name = uuid.uuid4().hex
    url = f"sqlite+pysqlite:///file:{name}?mode=memory&cache=shared&uri=true"
    return KeelSettings(
        _env_file=None,
        database_url=url,
        default_user="Tester",
        public_url="http://keel.test",
        widget_sql_key=Fernet.generate_key().decode("ascii"),
    )


@pytest.fixture
def settings() -> KeelSettings:
    """Settings pointed at a throwaway in-memory database.

    A file database spends about a second creating the schema on this machine,
    and nearly every test pays that cost. A named shared-cache database is
    still empty per test, and a second engine sees the same schema for as long
    as one connection stays open.
    """
    return _memory_settings()


@pytest.fixture
def engine(settings: KeelSettings) -> Iterator[Engine]:
    engine = create_db_engine(settings.resolved_database_url())
    held = engine.connect()
    Base.metadata.create_all(held)
    held.commit()
    factory = create_session_factory(engine)
    with factory() as session:
        seed_catalog(session)
        session.commit()
    yield engine
    held.close()
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    factory = create_session_factory(engine)
    with factory() as session:
        yield session


@pytest.fixture(scope="session")
def shared_app() -> Iterator[FastAPI]:
    """One application for the whole run.

    FastAPI analyzes every route's dependencies on an application's first
    request, which costs about half a second. Building one per test would pay
    that in every test.
    """
    application = create_app(_memory_settings())
    original_engine: Engine = application.state.engine
    yield application
    original_engine.dispose()


@pytest.fixture
def app(settings: KeelSettings, engine: Engine, shared_app: FastAPI) -> FastAPI:
    """An application whose schema already exists, on this test's database."""
    if settings.trusted_host_names():
        # The trusted-host middleware is fixed when the application is built.
        return create_app(settings)
    shared_app.state.settings = settings
    shared_app.state.engine = engine
    shared_app.state.session_factory = create_session_factory(engine)
    return shared_app
