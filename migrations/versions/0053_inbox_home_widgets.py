"""Inbox panels become default home widgets.

Revision ID: 0053
Revises: 0052
Create Date: 2026-12-30
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0053"
down_revision: str | None = "0052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INBOX_WIDGETS: tuple[tuple[str, str], ...] = (
    ("now", "Now"),
    ("due", "Due or overdue"),
    ("week", "Due this week"),
    ("month", "Due this month"),
    ("starting", "Starting or started"),
    ("assigned", "Assigned to me"),
    ("blocked", "Blocked"),
    ("sprint", "In the active sprint"),
    ("waiting", "Waiting this cycle"),
    ("completed", "Completed today"),
)
TYPE_CHECK = (
    "widget_type in ("
    "'sql_table', 'now', 'due', 'week', 'month', 'starting', "
    "'assigned', 'blocked', 'sprint', 'waiting', 'completed')"
)
OLD_TYPE_CHECK = "widget_type in ('sql_table')"
INBOX_LAYOUT = '{"height":1,"width":2}'


def upgrade() -> None:
    with op.batch_alter_table("user_widgets") as batch_op:
        batch_op.drop_constraint("ck_user_widgets_type", type_="check")
        batch_op.create_check_constraint("ck_user_widgets_type", TYPE_CHECK)
    op.create_index(
        "uq_user_widgets_inbox_type",
        "user_widgets",
        ["user_id", "widget_type"],
        unique=True,
        sqlite_where=sa.text("widget_type != 'sql_table'"),
    )
    op.create_table(
        "home_widget_seeds",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    _seed_existing_users()


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM user_widgets WHERE widget_type != 'sql_table'"))
    op.drop_index("uq_user_widgets_inbox_type", table_name="user_widgets")
    with op.batch_alter_table("user_widgets") as batch_op:
        batch_op.drop_constraint("ck_user_widgets_type", type_="check")
        batch_op.create_check_constraint("ck_user_widgets_type", OLD_TYPE_CHECK)
    op.drop_table("home_widget_seeds")


def _seed_existing_users() -> None:
    bind = op.get_bind()
    now = datetime.now(UTC).replace(tzinfo=None)
    users = bind.execute(sa.text("SELECT id FROM users")).fetchall()
    insert = sa.text(
        """
        INSERT INTO user_widgets (
            user_id, widget_type, title, sql_encrypted, configuration,
            position, layout, created_at, updated_at
        ) VALUES (
            :user_id, :widget_type, :title, '', '{}',
            :position, :layout, :created_at, :updated_at
        )
        """,
    )
    for (user_id,) in users:
        existing = bind.execute(
            sa.text(
                """
                SELECT id, position FROM user_widgets
                WHERE user_id = :user_id
                ORDER BY position, id
                """,
            ),
            {"user_id": user_id},
        ).fetchall()
        for widget_id, position in existing:
            bind.execute(
                sa.text(
                    "UPDATE user_widgets SET position = :position WHERE id = :id",
                ),
                {"position": int(position) + len(INBOX_WIDGETS), "id": widget_id},
            )
        for index, (widget_type, title) in enumerate(INBOX_WIDGETS):
            bind.execute(
                insert,
                {
                    "user_id": user_id,
                    "widget_type": widget_type,
                    "title": title,
                    "position": index,
                    "layout": INBOX_LAYOUT,
                    "created_at": now,
                    "updated_at": now,
                },
            )
        bind.execute(
            sa.text("INSERT INTO home_widget_seeds (user_id) VALUES (:id)"),
            {"id": user_id},
        )
