"""add remarks column to used_stock for internal dealer notes

Revision ID: 0021
Revises: 0020
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("used_stock", sa.Column("remarks", sa.Text, nullable=True))


def downgrade() -> None:
    op.drop_column("used_stock", "remarks")
