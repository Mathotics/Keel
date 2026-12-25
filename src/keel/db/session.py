from collections.abc import Generator

from fastapi import Request
from sqlalchemy.orm import Session, sessionmaker

from keel.db.engine import take_write_lock

READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# POST with a SQL body. The call only reads, so it must not take the write lock.
READ_PATHS = frozenset({"/api/v1/query"})


def session_factory_of(request: Request) -> sessionmaker[Session]:
    factory = request.app.state.session_factory
    assert isinstance(factory, sessionmaker)
    return factory


def get_session(request: Request) -> Generator[Session, None, None]:
    """One transaction per request: commit on success, roll back on failure."""
    session = session_factory_of(request)()
    if (
        request.method.upper() not in READ_METHODS
        and request.url.path not in READ_PATHS
    ):
        take_write_lock(session)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
