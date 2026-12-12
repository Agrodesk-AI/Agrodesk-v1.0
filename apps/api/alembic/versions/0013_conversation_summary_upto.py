"""Mitra M3: rolling conversation summary watermark

Revision ID: 0013
Revises: 0012

`conversations.summary` already exists. `summary_upto` records the time of the
last message folded into it, so each run sends the summary plus only the turns
after that point (design §3.4: flat cost per turn).
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("summary_upto", sa.TIMESTAMP(timezone=True)))


def downgrade() -> None:
    op.drop_column("conversations", "summary_upto")
