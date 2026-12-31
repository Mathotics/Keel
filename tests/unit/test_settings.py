import os

import pytest

from keel.paths import database_path
from keel.settings import KeelSettings, get_settings


@pytest.fixture
def unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    """`_env_file=None` ignores the .env file but not the shell it runs in."""
    for name in [name for name in os.environ if name.startswith("KEEL_")]:
        monkeypatch.delenv(name)


@pytest.mark.usefixtures("unconfigured")
def test_default_settings() -> None:
    settings = KeelSettings(_env_file=None)
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.reload is False
    assert settings.log_level == "info"
    assert settings.database_url is None
    assert settings.default_user is None
    assert settings.seed_sign_in is True
    assert settings.request_log_max_age_days == 30
    assert settings.request_log_max_bytes == 100 * 1024 * 1024
    assert settings.query_max_rows == 0
    assert settings.query_max_seconds == 0
    assert settings.widget_sql_key == ""
    assert settings.notification_read_retention_days == 3
    assert settings.notification_issued_retention_days == 14
    assert settings.notification_update_quiet_minutes == 5
    assert settings.public_url == ""
    assert settings.allowed_hosts == ""
    assert settings.configured_public_url() == ""
    assert settings.trusted_host_names() == []


@pytest.mark.usefixtures("unconfigured")
def test_database_url_defaults_to_the_user_data_directory() -> None:
    settings = KeelSettings(_env_file=None)
    url = settings.resolved_database_url()
    assert url.startswith("sqlite+pysqlite:///")
    assert url.endswith(database_path().as_posix())


def test_public_url_is_an_absolute_http_address() -> None:
    plain = KeelSettings(_env_file=None, public_url="https://keel.example/app/")
    assert plain.configured_public_url() == "https://keel.example/app"
    with_port = KeelSettings(_env_file=None, public_url="http://192.168.1.122:8000/")
    assert with_port.configured_public_url() == "http://192.168.1.122:8000"
    trimmed = KeelSettings(
        _env_file=None,
        public_url="https://keel.example/app/?next=1#section",
    )
    assert trimmed.configured_public_url() == "https://keel.example/app"
    hosts = KeelSettings(
        _env_file=None,
        allowed_hosts=" keel.example, 100.83.123.25 ",
    )
    assert hosts.trusted_host_names() == ["keel.example", "100.83.123.25"]


@pytest.mark.parametrize(
    "public_url",
    [
        "",
        "   ",
        "keel.example",
        "javascript:alert(1)",
        "http://user:secret@keel.example",
        "http://keel.example/\nreset",
    ],
)
def test_public_url_rejects_an_unusable_address(public_url: str) -> None:
    settings = KeelSettings(_env_file=None, public_url=public_url)
    assert settings.configured_public_url() == ""


def test_database_url_honours_configuration() -> None:
    settings = KeelSettings(_env_file=None, database_url="sqlite://")
    assert settings.resolved_database_url() == "sqlite://"


def test_get_settings_uses_env(monkeypatch: pytest.MonkeyPatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("KEEL_HOST", "0.0.0.0")
    monkeypatch.setenv("KEEL_PORT", "9001")
    monkeypatch.setenv("KEEL_RELOAD", "true")
    monkeypatch.setenv("KEEL_LOG_LEVEL", "debug")
    monkeypatch.setenv("KEEL_DEFAULT_USER", "Ada")
    settings = get_settings()
    assert settings.host == "0.0.0.0"
    assert settings.port == 9001
    assert settings.reload is True
    assert settings.log_level == "debug"
    assert settings.default_user == "Ada"
    get_settings.cache_clear()
