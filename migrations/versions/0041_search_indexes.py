"""FTS5 trigram indexes for substring search.

Revision ID: 0041
Revises: 0040
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

from keel.db.search import drop_search, install_search

revision: str = "0041"
down_revision: str | None = "0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    install_search(op.get_bind())


def downgrade() -> None:
    drop_search(op.get_bind())
