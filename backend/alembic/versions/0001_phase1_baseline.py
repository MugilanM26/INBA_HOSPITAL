"""Establish the initial migration revision without domain tables.

Revision ID: 0001_phase1_baseline
Revises:
"""

from typing import Union

from alembic import op

revision: str = "0001_phase1_baseline"
down_revision: Union[str, None] = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
