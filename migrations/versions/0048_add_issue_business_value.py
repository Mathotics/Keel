"""Add business value on issues and its history name.

Revision ID: 0048
Revises: 0047
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from keel.db.search import drop_search, install_search

revision: str = "0048"
down_revision: str | None = "0047"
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
    "target release",
)
NEW_FIELDS = (*OLD_FIELDS, "business value")


def _in_list(fields: tuple[str, ...]) -> str:
    return "field in (" + ", ".join(f"'{name}'" for name in fields) + ")"


def upgrade() -> None:
    bind = op.get_bind()
    drop_search(bind)
    with op.batch_alter_table("issues") as batch_op:
        batch_op.add_column(sa.Column("business_value", sa.Integer(), nullable=True))
        batch_op.create_check_constraint(
            "ck_issues_business_value_not_negative",
            "business_value is null or business_value >= 0",
        )
    with op.batch_alter_table("issue_history") as batch_op:
        batch_op.drop_constraint("ck_issue_history_field", type_="check")
        batch_op.create_check_constraint(
            "ck_issue_history_field",
            _in_list(NEW_FIELDS),
        )
    install_search(bind)


def downgrade() -> None:
    bind = op.get_bind()
    drop_search(bind)
    op.execute(sa.text("DELETE FROM issue_history WHERE field = 'business value'"))
    with op.batch_alter_table("issue_history") as batch_op:
        batch_op.drop_constraint("ck_issue_history_field", type_="check")
        batch_op.create_check_constraint(
            "ck_issue_history_field",
            _in_list(OLD_FIELDS),
        )
    with op.batch_alter_table("issues") as batch_op:
        batch_op.drop_constraint(
            "ck_issues_business_value_not_negative",
            type_="check",
        )
        batch_op.drop_column("business_value")
    install_search(bind)
