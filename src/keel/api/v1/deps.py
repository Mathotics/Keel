from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from keel.db.models import User
from keel.db.session import get_session
from keel.services.identity import (
    SESSION_COOKIE,
    bind_acting_user,
    user_for_request,
)


def get_request_session(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> Session:
    """Bind the signed-in user so history names a person."""
    bind_acting_user(_caller(request, session))
    return session


def _caller(request: Request, session: Session) -> User | None:
    return user_for_request(
        request.scope,
        session,
        authorization=request.headers.get("authorization"),
        session_cookie=request.cookies.get(SESSION_COOKIE),
    )


SessionDep = Annotated[Session, Depends(get_request_session)]


def get_acting_user(request: Request, session: SessionDep) -> User | None:
    """The signed-in user, so the API defaults reporters and authors."""
    return _caller(request, session)


ActingUserDep = Annotated[User | None, Depends(get_acting_user)]
