"""Mitra M2: facts the agent collected on a lead

Revision ID: 0012
Revises: 0011

`leads.qualification` holds what the customer told Mitra (model interest,
village, purchase timeline, finance, trade-in, land). Mitra merges new facts in
and never erases a known one, so it doesn't ask the same question twice.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "leads",
        sa.Column("qualification", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )


def downgrade() -> None:
    op.drop_column("leads", "qualification")
