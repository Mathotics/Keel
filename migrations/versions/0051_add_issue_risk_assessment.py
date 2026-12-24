"""Add risk assessment on issues and its history name.

Revision ID: 0051
Revises: 0050
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from keel.db.search import drop_search, install_search

revision: str = "0051"
down_revision: str | None = "0050"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RISKS = ("critical", "high", "medium", "low")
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
    "impact",
    "approver",
)
NEW_FIELDS = (*OLD_FIELDS, "risk assessment")


def _in_list(fields: tuple[str, ...]) -> str:
    return "field in (" + ", ".join(f"'{name}'" for name in fields) + ")"


def upgrade() -> None:
    bind = op.get_bind()
    drop_search(bind)
    with op.batch_alter_table("issues") as batch_op:
        batch_op.add_column(
            sa.Column(
                "risk_assessment",
                sa.Enum(*RISKS, name="ck_issues_risk_assessment", native_enum=False),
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
    op.execute(sa.text("DELETE FROM issue_history WHERE field = 'risk assessment'"))
    with op.batch_alter_table("issue_history") as batch_op:
        batch_op.drop_constraint("ck_issue_history_field", type_="check")
        batch_op.create_check_constraint(
            "ck_issue_history_field",
            _in_list(OLD_FIELDS),
        )
    with op.batch_alter_table("issues") as batch_op:
        batch_op.drop_column("risk_assessment")
    install_search(bind)
