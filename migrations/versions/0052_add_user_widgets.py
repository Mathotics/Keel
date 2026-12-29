"""Saved home widgets, with SQL stored encrypted.

Revision ID: 0052
Revises: 0051
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0052"
down_revision: str | None = "0051"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_widgets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("widget_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("sql_encrypted", sa.Text(), server_default="", nullable=False),
        sa.Column("configuration", sa.Text(), server_default="{}", nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "layout",
            sa.Text(),
            server_default='{"height":1,"width":1}',
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "widget_type in ('sql_table')",
            name="ck_user_widgets_type",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_user_widgets_user_position",
        "user_widgets",
        ["user_id", "position"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_widgets_user_position", table_name="user_widgets")
    op.drop_table("user_widgets")
