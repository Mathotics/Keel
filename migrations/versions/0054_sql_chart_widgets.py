"""Pie, bar, and line chart home widgets.

Revision ID: 0054
Revises: 0053
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0054"
down_revision: str | None = "0053"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TYPE_CHECK = (
    "widget_type in ("
    "'sql_table', 'sql_pie', 'sql_bar', 'sql_line', "
    "'now', 'due', 'week', 'month', 'starting', "
    "'assigned', 'blocked', 'sprint', 'waiting', 'completed')"
)
OLD_TYPE_CHECK = (
    "widget_type in ("
    "'sql_table', 'now', 'due', 'week', 'month', 'starting', "
    "'assigned', 'blocked', 'sprint', 'waiting', 'completed')"
)
INBOX_WHERE = (
    "widget_type in ("
    "'now', 'due', 'week', 'month', 'starting', "
    "'assigned', 'blocked', 'sprint', 'waiting', 'completed')"
)


def upgrade() -> None:
    op.drop_index("uq_user_widgets_inbox_type", table_name="user_widgets")
    with op.batch_alter_table("user_widgets") as batch_op:
        batch_op.drop_constraint("ck_user_widgets_type", type_="check")
        batch_op.create_check_constraint("ck_user_widgets_type", TYPE_CHECK)
    op.create_index(
        "uq_user_widgets_inbox_type",
        "user_widgets",
        ["user_id", "widget_type"],
        unique=True,
        sqlite_where=sa.text(INBOX_WHERE),
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text(
            "DELETE FROM user_widgets WHERE widget_type in "
            "('sql_pie', 'sql_bar', 'sql_line')",
        ),
    )
    op.drop_index("uq_user_widgets_inbox_type", table_name="user_widgets")
    with op.batch_alter_table("user_widgets") as batch_op:
        batch_op.drop_constraint("ck_user_widgets_type", type_="check")
        batch_op.create_check_constraint("ck_user_widgets_type", OLD_TYPE_CHECK)
    op.create_index(
        "uq_user_widgets_inbox_type",
        "user_widgets",
        ["user_id", "widget_type"],
        unique=True,
        sqlite_where=sa.text("widget_type != 'sql_table'"),
    )
