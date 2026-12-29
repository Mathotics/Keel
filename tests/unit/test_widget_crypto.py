from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from keel.domain.errors import WidgetKeyError
from keel.services.widget_crypto import decrypt_sql, encrypt_sql
from keel.settings import KeelSettings


def test_encrypt_round_trip_hides_the_sql() -> None:
    settings = KeelSettings(
        _env_file=None,
        widget_sql_key=Fernet.generate_key().decode("ascii"),
    )
    token = encrypt_sql(settings, "SELECT title FROM issues")
    assert "SELECT" not in token
    assert decrypt_sql(settings, token) == "SELECT title FROM issues"


def test_a_bad_token_or_key_is_refused() -> None:
    settings = KeelSettings(
        _env_file=None,
        widget_sql_key=Fernet.generate_key().decode("ascii"),
    )
    with pytest.raises(WidgetKeyError):
        decrypt_sql(settings, "")
    with pytest.raises(WidgetKeyError):
        decrypt_sql(settings, "not-a-token")
    broken = KeelSettings(_env_file=None, widget_sql_key="short")
    with pytest.raises(WidgetKeyError):
        encrypt_sql(broken, "SELECT 1")


def test_an_unset_key_is_kept_beside_the_database(tmp_path: Path) -> None:
    db = tmp_path / "keel.db"
    settings = KeelSettings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{db.as_posix()}",
    )
    token = encrypt_sql(settings, "SELECT 1")
    assert (tmp_path / "widget_sql.key").is_file()
    assert decrypt_sql(settings, token) == "SELECT 1"
