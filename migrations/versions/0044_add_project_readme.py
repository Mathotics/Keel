"""Add a project README, separate from the short description.

Revision ID: 0044
Revises: 0043
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from keel.db.search import drop_search, install_search

revision: str = "0044"
down_revision: str | None = "0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "readme",
                sa.Text(),
                server_default="",
                nullable=False,
            ),
        )
    bind = op.get_bind()
    drop_search(bind)
    install_search(bind)


def downgrade() -> None:
    bind = op.get_bind()
    drop_search(bind)
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_column("readme")
    install_search(bind)
