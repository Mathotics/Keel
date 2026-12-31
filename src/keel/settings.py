from functools import lru_cache
from urllib.parse import urlsplit, urlunsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from keel.paths import database_path


class KeelSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="KEEL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8000
    # Absolute http(s) address people open. Reset links use this, not Host.
    public_url: str = ""
    # Comma-separated hostnames. Empty accepts any Host header.
    allowed_hosts: str = ""
    reload: bool = False
    log_level: str = "info"
    database_url: str | None = None
    default_user: str | None = None
    seed_sign_in: bool = True
    # 0 turns that limit off. Age is checked first, then the log's own storage.
    request_log_max_age_days: int = 30
    request_log_max_bytes: int = 100 * 1024 * 1024
    # 0 turns that limit off. Both start off on a new server.
    query_max_rows: int = Field(default=0, ge=0)
    query_max_seconds: int = Field(default=0, ge=0)
    # Fernet key for saved widget SQL. Empty keeps a key file beside the database.
    widget_sql_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    # 0 turns that one cap off. A notice goes at the earlier deadline that is on.
    notification_read_retention_days: int = Field(default=3, ge=0)
    notification_issued_retention_days: int = Field(default=14, ge=0)
    # 0 sends an update email and phone alert at the end of the request.
    notification_update_quiet_minutes: int = Field(default=5, ge=0)
    # Empty sends no phone alert. "fcm" or "ntfy" uses only that provider.
    push_provider: str = ""
    fcm_credentials_file: str = ""
    ntfy_base_url: str = ""
    ntfy_token: str = ""

    def resolved_database_url(self) -> str:
        """The configured URL, or a SQLite file in the user data directory."""
        if self.database_url:
            return self.database_url
        return f"sqlite+pysqlite:///{database_path().as_posix()}"

    def configured_public_url(self) -> str:
        """Absolute http(s) base for emailed links, or empty when unusable.

        Query and fragment are dropped. Userinfo, a missing host, or a scheme
        other than http or https makes this empty so callers refuse to send.
        """
        raw = self.public_url.strip()
        controls = any(
            ord(character) < 32 or ord(character) == 127 for character in raw
        )
        if not raw or controls:
            return ""
        parsed = urlsplit(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return ""
        if parsed.username is not None or parsed.password is not None:
            return ""
        path = parsed.path.rstrip("/")
        return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))

    def trusted_host_names(self) -> list[str]:
        """Hostnames allowed in the Host header. Empty means do not check."""
        return [part.strip() for part in self.allowed_hosts.split(",") if part.strip()]


@lru_cache
def get_settings() -> KeelSettings:
    return KeelSettings()
