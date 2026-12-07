"""Store refused sign-ins so the throttle survives a restart.

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "login_failures",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_host", sa.String(length=255), nullable=False),
        sa.Column("username_key", sa.String(length=100), nullable=False),
        sa.Column("attempted_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_login_failures_host_time",
        "login_failures",
        ["client_host", "attempted_at"],
    )
    op.create_index(
        "ix_login_failures_host_name_time",
        "login_failures",
        ["client_host", "username_key", "attempted_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_login_failures_host_name_time", table_name="login_failures")
    op.drop_index("ix_login_failures_host_time", table_name="login_failures")
    op.drop_table("login_failures")
