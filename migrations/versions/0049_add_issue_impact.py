"""Add impact on issues and its history name.

Revision ID: 0049
Revises: 0048
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from keel.db.search import drop_search, install_search

revision: str = "0049"
down_revision: str | None = "0048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

IMPACTS = ("critical", "high", "medium", "low")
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
    "business value",
)
NEW_FIELDS = (*OLD_FIELDS, "impact")


def _in_list(fields: tuple[str, ...]) -> str:
    return "field in (" + ", ".join(f"'{name}'" for name in fields) + ")"


def upgrade() -> None:
    bind = op.get_bind()
    drop_search(bind)
    with op.batch_alter_table("issues") as batch_op:
        batch_op.add_column(
            sa.Column(
                "impact",
                sa.Enum(*IMPACTS, name="ck_issues_impact", native_enum=False),
                nullable=True,
            ),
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
    op.execute(sa.text("DELETE FROM issue_history WHERE field = 'impact'"))
    with op.batch_alter_table("issue_history") as batch_op:
        batch_op.drop_constraint("ck_issue_history_field", type_="check")
        batch_op.create_check_constraint(
            "ck_issue_history_field",
            _in_list(OLD_FIELDS),
        )
    with op.batch_alter_table("issues") as batch_op:
        batch_op.drop_column("impact")
    install_search(bind)
