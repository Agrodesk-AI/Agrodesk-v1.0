"""rolling conversation summary

Revision ID: 0025
Revises: 0024

`conversations.summary` existed but nothing wrote it. Long WhatsApp threads now fold
older turns into it, tracked by `summary_message_count`, so the draft prompt can keep a
short verbatim window without losing the start of the conversation.
`agent_runs.summary_updated` records which runs paid for a refresh.
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column("summary_message_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "agent_runs",
        sa.Column("summary_updated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("agent_runs", "summary_updated")
    op.drop_column("conversations", "summary_message_count")
