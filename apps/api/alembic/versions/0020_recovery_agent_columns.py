"""recovery agent — add nudge tracking columns to customer_dues

Revision ID: 0020
Revises: 0019

Adds last_nudge_at, nudge_count, write_off_candidate for automated recovery sweep.
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0020"
down_revision: str = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "customer_dues",
        sa.Column("last_nudge_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.add_column(
        "customer_dues",
        sa.Column("nudge_count", sa.SmallInteger(), nullable=False, server_default="0"),
    )
    op.add_column(
        "customer_dues",
        sa.Column("write_off_candidate", sa.Boolean(), nullable=False, server_default="false"),
    )


def downgrade() -> None:
    op.drop_column("customer_dues", "write_off_candidate")
    op.drop_column("customer_dues", "nudge_count")
    op.drop_column("customer_dues", "last_nudge_at")
