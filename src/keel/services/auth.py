import hashlib
import secrets
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from keel.db.models import ApiToken, AuthSession, LoginFailure, User
from keel.db.models.user import utc_now
from keel.domain.errors import (
    CurrentPasswordError,
    InvalidPasswordError,
    InvalidTokenLabelError,
    NotFoundError,
    PasswordMismatchError,
)
from keel.services import users as user_service
from keel.services.passwords import (
    burn_password_check,
    hash_password,
    needs_rehash,
    verify_password,
)

SESSION_TTL = timedelta(days=14)
SESSION_MAX_AGE = int(SESSION_TTL.total_seconds())
MAX_FAILURES = 8
IP_FAILURE_LIMIT = 32
FAILURE_WINDOW = timedelta(minutes=15)
# Rewriting last_used_at on every call turns each read into a SQLite commit.
SEEN_WINDOW = timedelta(seconds=60)
GENERIC_LOGIN_FAILURE = "Those credentials are not recognized."
LOCKED_LOGIN = "Too many attempts. Try again later."
TOKEN_PREFIX_LENGTH = 12


def reset_attempts(session: Session) -> None:
    session.execute(delete(LoginFailure))
    session.commit()


def authenticate(
    session: Session,
    username: str,
    password: str,
    *,
    client_host: str,
) -> User:
    login = username.strip()
    key = _name_key(login)
    host = _host(client_host)
    if _is_locked(session, host, key):
        raise LoginRefused(LOCKED_LOGIN)
    user = user_service.find_by_username(session, login) if login else None
    if user is None or not _password_matches(user, password):
        if user is None:
            burn_password_check(password)
        _record_failure(session, host, key)
        raise LoginRefused(GENERIC_LOGIN_FAILURE)
    _clear_failures(session, host, key)
    return user


def change_password(
    session: Session,
    user: User,
    current: str,
    new: str,
    confirm: str,
    *,
    client_host: str,
) -> str:
    """Set a new password and return a fresh session secret."""
    key = _name_key(user.username)
    host = _host(client_host)
    if _is_locked(session, host, key):
        raise LoginRefused(LOCKED_LOGIN)
    if not _password_matches(user, current):
        _record_failure(session, host, key)
        raise CurrentPasswordError("The current password is wrong.")
    _clear_failures(session, host, key)
    if new != confirm:
        raise PasswordMismatchError("The new passwords do not match.")
    if user.password_hash and verify_password(user.password_hash, new):
        raise InvalidPasswordError("Choose a different password.")
    user_service.set_password(session, user, new)
    revoke_sessions(session, user.id)
    return start_session(session, user)


class LoginRefused(Exception):
    """A sign-in that must not say whether the username exists."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class IssuedToken:
    def __init__(self, row: ApiToken, secret: str) -> None:
        self.row = row
        self.secret = secret


def start_session(session: Session, user: User) -> str:
    raw = secrets.token_urlsafe(32)
    now = utc_now()
    session.add(
        AuthSession(
            user_id=user.id,
            token_hash=_digest(raw),
            created_at=now,
            expires_at=now + SESSION_TTL,
            last_seen_at=now,
        ),
    )
    session.flush()
    return raw


def user_for_session(
    session: Session,
    raw_token: str,
    *,
    touch: bool = True,
) -> User | None:
    if not raw_token:
        return None
    row = session.scalars(
        select(AuthSession).where(AuthSession.token_hash == _digest(raw_token)),
    ).first()
    if row is None:
        return None
    now = utc_now()
    if _aware(row.expires_at) <= now:
        session.delete(row)
        session.info["keel_auth_write"] = True
        session.flush()
        return None
    if touch and not _seen_recently(row.last_seen_at, now):
        row.last_seen_at = now
        session.info["keel_auth_write"] = True
        session.flush()
    return session.get(User, row.user_id)


def revoke_session_token(session: Session, raw_token: str) -> None:
    if not raw_token:
        return
    session.execute(
        delete(AuthSession).where(AuthSession.token_hash == _digest(raw_token)),
    )
    session.flush()


def revoke_sessions(session: Session, user_id: int) -> None:
    session.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
    session.flush()


def clean_label(label: str) -> str:
    cleaned = label.strip()
    if not cleaned:
        raise InvalidTokenLabelError("A token needs a label.")
    if len(cleaned) > 100:
        raise InvalidTokenLabelError("A token label may be at most 100 characters.")
    return cleaned


def create_token(session: Session, user: User, label: str) -> IssuedToken:
    cleaned = clean_label(label)
    raw = "keel_" + secrets.token_urlsafe(32)
    now = utc_now()
    row = ApiToken(
        user_id=user.id,
        label=cleaned,
        token_prefix=raw[:TOKEN_PREFIX_LENGTH],
        token_hash=_digest(raw),
        created_at=now,
    )
    session.add(row)
    session.flush()
    return IssuedToken(row, raw)


def list_tokens(session: Session, user_id: int) -> Sequence[ApiToken]:
    return session.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user_id, ApiToken.revoked_at.is_(None))
        .order_by(ApiToken.created_at, ApiToken.id),
    ).all()


def rename_token(session: Session, user_id: int, token_id: int, label: str) -> ApiToken:
    row = _live_token(session, user_id, token_id)
    row.label = clean_label(label)
    session.flush()
    return row


def revoke_token(session: Session, user_id: int, token_id: int) -> None:
    row = _live_token(session, user_id, token_id)
    row.revoked_at = utc_now()
    session.flush()


def _live_token(session: Session, user_id: int, token_id: int) -> ApiToken:
    row = session.get(ApiToken, token_id)
    if row is None or row.user_id != user_id or row.revoked_at is not None:
        raise NotFoundError("No such token.")
    return row


def user_for_api_token(
    session: Session,
    raw_token: str,
    *,
    touch: bool = True,
) -> User | None:
    if not raw_token:
        return None
    row = session.scalars(
        select(ApiToken).where(ApiToken.token_hash == _digest(raw_token)),
    ).first()
    if row is None or row.revoked_at is not None:
        return None
    now = utc_now()
    if touch and not _seen_recently(row.last_used_at, now):
        row.last_used_at = now
        session.info["keel_auth_write"] = True
        session.flush()
    user = session.get(User, row.user_id)
    return user


def _password_matches(user: User, password: str) -> bool:
    stored = user.password_hash
    if not stored:
        burn_password_check(password)
        return False
    if not verify_password(stored, password):
        return False
    if needs_rehash(stored):
        user.password_hash = hash_password(password)
    return True


def _digest(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _seen_recently(value: datetime | None, now: datetime) -> bool:
    if value is None:
        return False
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return now - value < SEEN_WINDOW


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _record_failure(session: Session, host: str, key: str) -> None:
    now = utc_now()
    _drop_expired(session, now)
    session.add(
        LoginFailure(client_host=host, username_key=key, attempted_at=now),
    )
    # The login route rolls this session back. Commit so the refusal stays.
    session.commit()


def _clear_failures(session: Session, host: str, key: str) -> None:
    session.execute(
        delete(LoginFailure).where(
            LoginFailure.client_host == host,
            LoginFailure.username_key == key,
        ),
    )
    session.flush()


def _is_locked(session: Session, host: str, key: str) -> bool:
    now = utc_now()
    cutoff = now - FAILURE_WINDOW
    pair = _count(session, host, key, cutoff)
    address = _count(session, host, None, cutoff)
    return pair >= MAX_FAILURES or address >= IP_FAILURE_LIMIT


def _count(
    session: Session,
    host: str,
    key: str | None,
    cutoff: datetime,
) -> int:
    query = (
        select(func.count())
        .select_from(LoginFailure)
        .where(
            LoginFailure.client_host == host,
            LoginFailure.attempted_at >= cutoff,
        )
    )
    if key is not None:
        query = query.where(LoginFailure.username_key == key)
    counted = session.scalar(query)
    return int(counted or 0)


def _drop_expired(session: Session, now: datetime) -> None:
    session.execute(
        delete(LoginFailure).where(
            LoginFailure.attempted_at < now - FAILURE_WINDOW,
        ),
    )


def _host(value: str) -> str:
    return value.strip()[:255]


def _name_key(username: str) -> str:
    return username.strip().casefold()[:100]
