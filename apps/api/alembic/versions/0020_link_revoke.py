"""add revoked_at to lead_stock_links for link revocation

Revision ID: 0020
Revises: 0019
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "lead_stock_links",
        sa.Column("revoked_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("lead_stock_links", "revoked_at")
