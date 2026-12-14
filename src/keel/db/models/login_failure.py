from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from keel.db.base import Base
from keel.db.models.user import utc_now


class LoginFailure(Base):
    """One refused sign-in, kept so a restart does not clear the throttle."""

    __tablename__ = "login_failures"
    __table_args__ = (
        Index("ix_login_failures_host_time", "client_host", "attempted_at"),
        Index(
            "ix_login_failures_host_name_time",
            "client_host",
            "username_key",
            "attempted_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_host: Mapped[str] = mapped_column(String(255))
    username_key: Mapped[str] = mapped_column(String(100))
    attempted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
