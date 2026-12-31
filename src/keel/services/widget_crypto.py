"""Encrypt saved widget SQL at rest.

The running server decrypts a command to show it to the widget owner and to
run it. The key lives in settings, or in a file the server owner can read.
"""

from __future__ import annotations

from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.engine.url import make_url

from keel.domain.errors import WidgetKeyError
from keel.paths import data_dir
from keel.settings import KeelSettings

_MEMORY_KEYS: dict[str, bytes] = {}
_KEY_NAME = "widget_sql.key"


def encrypt_sql(settings: KeelSettings, sql: str) -> str:
    token = _fernet(settings).encrypt(sql.encode("utf-8"))
    return token.decode("ascii")


def decrypt_sql(settings: KeelSettings, token: str) -> str:
    if not token:
        raise WidgetKeyError("The saved widget SQL could not be read.")
    try:
        plain = _fernet(settings).decrypt(token.encode("ascii"))
    except (InvalidToken, ValueError) as exc:
        raise WidgetKeyError("The saved widget SQL could not be read.") from exc
    return plain.decode("utf-8")


def _fernet(settings: KeelSettings) -> Fernet:
    try:
        return Fernet(_key_bytes(settings))
    except (ValueError, TypeError) as exc:
        raise WidgetKeyError("The widget SQL key is not usable.") from exc


def _key_bytes(settings: KeelSettings) -> bytes:
    configured = settings.widget_sql_key.strip()
    if configured:
        return configured.encode("ascii")
    url = settings.resolved_database_url()
    path = _key_path(url)
    if path is None:
        cached = _MEMORY_KEYS.get(url)
        if cached is None:
            cached = Fernet.generate_key()
            _MEMORY_KEYS[url] = cached
        return cached
    if path.is_file():
        stored = path.read_bytes().strip()
        if stored:
            return stored
    key = Fernet.generate_key()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(key + b"\n")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return key


def _key_path(url: str) -> Path | None:
    parsed = make_url(url)
    database = parsed.database
    if not database or database == ":memory:" or database.startswith("file:"):
        return None
    return Path(database).expanduser().resolve().parent / _KEY_NAME


def default_key_path() -> Path:
    return data_dir() / _KEY_NAME
