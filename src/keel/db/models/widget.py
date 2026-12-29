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
)
from sqlalchemy.orm import Mapped, mapped_column

from keel.db.base import Base
from keel.db.models.user import utc_now
from keel.domain.widget import MAX_TITLE_LENGTH


class UserWidget(Base):
    """One widget on a person's home page. SQL is stored encrypted."""

    __tablename__ = "user_widgets"
    __table_args__ = (
        CheckConstraint(
            "widget_type in ('sql_table')",
            name="ck_user_widgets_type",
        ),
        Index("ix_user_widgets_user_position", "user_id", "position"),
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
