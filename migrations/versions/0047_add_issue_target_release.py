"""Add issue target release and allow it on issue_history.field

Revision ID: 0047
Revises: 0046
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from keel.db.search import drop_search, install_search

revision: str = "0047"
down_revision: str | None = "0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_FIELDS = (
    "status",
    "assignee",
    "sprint",
    "estimate",
    "remaining",
    "time spent",
    "story points",
    "due date",
    "parent",
    "type",
    "title",
    "description",
    "definition of done",
    "priority",
    "labels",
    "location",
    "planned value",
    "earned value",
    "actual cost",
)
NEW_FIELDS = (*OLD_FIELDS, "target release")


def _in_list(fields: tuple[str, ...]) -> str:
    return "field in (" + ", ".join(f"'{name}'" for name in fields) + ")"


def upgrade() -> None:
    with op.batch_alter_table("issues", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "target_release",
                sa.String(length=300),
                server_default="",
                nullable=False,
            ),
        )
    with op.batch_alter_table("issue_history") as batch_op:
        batch_op.drop_constraint("ck_issue_history_field", type_="check")
        batch_op.create_check_constraint(
            "ck_issue_history_field",
            _in_list(NEW_FIELDS),
        )
    bind = op.get_bind()
    drop_search(bind)
    install_search(bind)


def downgrade() -> None:
    bind = op.get_bind()
    drop_search(bind)
    op.execute(sa.text("DELETE FROM issue_history WHERE field = 'target release'"))
    with op.batch_alter_table("issue_history") as batch_op:
        batch_op.drop_constraint("ck_issue_history_field", type_="check")
        batch_op.create_check_constraint(
            "ck_issue_history_field",
            _in_list(OLD_FIELDS),
        )
    with op.batch_alter_table("issues", schema=None) as batch_op:
        batch_op.drop_column("target_release")
    install_search(bind)
