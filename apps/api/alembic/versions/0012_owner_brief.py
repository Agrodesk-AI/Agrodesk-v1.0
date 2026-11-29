"""owner dashboard + daily brief

Revision ID: 0012
Revises: 0010

Design v1 §3.5 (`send_daily_brief`, 08:30 IST per-dealer configurable) and
§1.1 (owner dashboard). Numbered 0012 so it does not collide with 0011 on the
farmer-side branch; whichever lands second re-points `down_revision`.

- dealers.brief_enabled / brief_time: per-dealer brief switch + local time.
- outbox can now target a staff user (the owner's brief) instead of a
  customer: exactly one of customer_id / recipient_user_id is set.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0012"
down_revision: str | None = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dealers",
        sa.Column("brief_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "dealers",
        sa.Column("brief_time", sa.Time(), nullable=False, server_default=sa.text("'08:30'::time")),
    )

    op.alter_column("outbox", "customer_id", nullable=True)
    op.add_column(
        "outbox",
        sa.Column(
            "recipient_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.create_check_constraint(
        "outbox_one_recipient",
        "outbox",
        "(customer_id IS NULL) <> (recipient_user_id IS NULL)",
    )
    op.create_index(
        "outbox_recipient_user_idx",
        "outbox",
        ["recipient_user_id"],
        postgresql_where=sa.text("recipient_user_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.execute("DELETE FROM outbox WHERE recipient_user_id IS NOT NULL")
    op.drop_index("outbox_recipient_user_idx", table_name="outbox")
    op.drop_constraint("outbox_one_recipient", "outbox", type_="check")
    op.drop_column("outbox", "recipient_user_id")
    op.alter_column("outbox", "customer_id", nullable=False)
    op.drop_column("dealers", "brief_time")
    op.drop_column("dealers", "brief_enabled")
