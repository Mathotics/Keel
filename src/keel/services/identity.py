from collections.abc import MutableMapping
from contextvars import ContextVar, Token
from typing import Any, NamedTuple

from sqlalchemy.orm import Session, object_session

from keel.db.models import User
from keel.services import auth as auth_service

SESSION_COOKIE = "keel_session"
TOKEN_FLASH_COOKIE = "keel_token_flash"

_acting_display_name: ContextVar[str | None] = ContextVar(
    "keel_acting_display_name",
    default=None,
)
_acting_user_id: ContextVar[int | None] = ContextVar(
    "keel_acting_user_id",
    default=None,
)


class ActingUserToken(NamedTuple):
    name: Token[str | None]
    user_id: Token[int | None]


def bind_acting_user(user: User | None) -> ActingUserToken:
    if user is None:
        return bind_acting_caller(None, None)
    return bind_acting_caller(user.id, user.display_name)


def bind_acting_caller(user_id: int | None, name: str | None) -> ActingUserToken:
    return ActingUserToken(
        _acting_display_name.set(name),
        _acting_user_id.set(user_id),
    )


def reset_acting_user(token: ActingUserToken | None = None) -> None:
    """Clear the bound actor. Token reset can fail across TestClient contexts."""
    if token is not None:
        try:
            _acting_display_name.reset(token.name)
            _acting_user_id.reset(token.user_id)
            return
        except ValueError:
            pass
    _acting_display_name.set(None)
    _acting_user_id.set(None)


def acting_display_name() -> str | None:
    return _acting_display_name.get()


def acting_user_id() -> int | None:
    return _acting_user_id.get()


def resolve_current_user(
    session: Session,
    *,
    authorization: str | None,
    session_cookie: str | None,
    touch: bool = True,
) -> User | None:
    """The caller is a bearer token or a session cookie. Nothing else counts.

    A present Authorization header that is not a valid token does not fall
    through to the cookie. ``touch`` records last use; gatekeeping lookups
    leave it false so they do not write.
    """
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return None
        return auth_service.user_for_api_token(session, token.strip(), touch=touch)
    if session_cookie:
        return auth_service.user_for_session(session, session_cookie, touch=touch)
    return None


def finish_lookup(session: Session) -> None:
    """Keep a revoked session or a last-seen update. Drop a read-only lookup."""
    if (
        session.info.get("keel_auth_write")
        or session.deleted
        or session.dirty
        or session.new
    ):
        session.commit()
        return
    session.rollback()


def remember_caller(scope: MutableMapping[str, Any], user: User | None) -> None:
    """Store the caller resolved for this request. Later steps reuse the id."""
    state = scope.setdefault("state", {})
    state["keel_caller_set"] = True
    state["keel_caller_id"] = None if user is None else user.id
    state["keel_caller_name"] = None if user is None else user.display_name


def remembered_caller(
    scope: MutableMapping[str, Any],
) -> tuple[bool, int | None, str | None]:
    """Whether this request already resolved a caller, and that caller's id."""
    state = scope.get("state") or {}
    if not state.get("keel_caller_set"):
        return False, None, None
    user_id = state.get("keel_caller_id")
    name = state.get("keel_caller_name")
    return True, user_id if isinstance(user_id, int) else None, name


def load_request_user(scope: MutableMapping[str, Any], session: Session) -> User | None:
    """The caller for this request, loaded once into ``session``.

    Returns ``None`` when this request has not resolved a caller yet. The
    caller then resolves once and passes that user to ``adopt_request_user``.
    A user left behind by a closed session is loaded again here. Its primary
    key may have expired on rollback, so the id has to come from the request.
    """
    state = scope.setdefault("state", {})
    if state.get("keel_user_loaded"):
        loaded = state.get("keel_user")
        if not isinstance(loaded, User) or object_session(loaded) is session:
            return loaded if isinstance(loaded, User) else None
    found, user_id, _name = remembered_caller(scope)
    if not found:
        return None
    user = None if user_id is None else session.get(User, user_id)
    state["keel_user_loaded"] = True
    state["keel_user"] = user
    return user


def user_for_request(
    scope: MutableMapping[str, Any],
    session: Session,
    *,
    authorization: str | None,
    session_cookie: str | None,
) -> User | None:
    """Reuse the gate's caller. Resolve once when the gate did not run."""
    found, _user_id, _name = remembered_caller(scope)
    if found:
        return load_request_user(scope, session)
    return adopt_request_user(
        scope,
        resolve_current_user(
            session,
            authorization=authorization,
            session_cookie=session_cookie,
        ),
    )


def adopt_request_user(
    scope: MutableMapping[str, Any],
    user: User | None,
) -> User | None:
    """Remember a caller resolved outside the gate and reuse that object."""
    remember_caller(scope, user)
    state = scope.setdefault("state", {})
    state["keel_user_loaded"] = True
    state["keel_user"] = user
    return user
