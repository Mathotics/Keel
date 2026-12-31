"""Saved home widgets for one signed-in person."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from keel.db.base import Base
from keel.db.models.user import utc_now
from keel.domain.widget import (
    INBOX_WIDGET_TYPES,
    MAX_TITLE_LENGTH,
    SQL_WIDGET_TYPES,
)

_TYPE_LIST = ", ".join(
    f"'{kind}'" for kind in (*sorted(SQL_WIDGET_TYPES), *INBOX_WIDGET_TYPES)
)
_INBOX_WHERE = (
    "widget_type in (" + ", ".join(f"'{kind}'" for kind in INBOX_WIDGET_TYPES) + ")"
)


class HomeWidgetSeed(Base):
    """Marks that a person's default inbox widgets have been written once."""

    __tablename__ = "home_widget_seeds"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )


class UserWidget(Base):
    """One widget on a person's home page. SQL is stored encrypted."""

    __tablename__ = "user_widgets"
    __table_args__ = (
        CheckConstraint(
            f"widget_type in ({_TYPE_LIST})",
            name="ck_user_widgets_type",
        ),
        Index("ix_user_widgets_user_position", "user_id", "position"),
        Index(
            "uq_user_widgets_inbox_type",
            "user_id",
            "widget_type",
            unique=True,
            sqlite_where=text(_INBOX_WHERE),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    widget_type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(MAX_TITLE_LENGTH))
    sql_encrypted: Mapped[str] = mapped_column(Text, default="", server_default="")
    configuration: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    position: Mapped[int] = mapped_column(Integer, default=0)
    layout: Mapped[str] = mapped_column(
        Text,
        default='{"height":1,"width":1}',
        server_default='{"height":1,"width":1}',
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
