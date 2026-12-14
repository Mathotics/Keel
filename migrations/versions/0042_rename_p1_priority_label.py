"""Rewrite the saved P1 priority label from Blocker to Highest.

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

from keel.services.history import rewrite_saved_priority_label

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_LABEL = "P1 — Blocker"
NEW_LABEL = "P1 — Highest"


def upgrade() -> None:
    rewrite_saved_priority_label(op.get_bind(), OLD_LABEL, NEW_LABEL)


def downgrade() -> None:
    rewrite_saved_priority_label(op.get_bind(), NEW_LABEL, OLD_LABEL)
