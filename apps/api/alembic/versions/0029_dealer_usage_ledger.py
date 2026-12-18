"""Add the tenant-scoped dealer usage ledger."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "usage_ledger",
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("month", sa.Date(), primary_key=True),
        sa.Column(
            "type",
            sa.Enum(
                "agent_tokens",
                "wa_messages",
                "kb_storage",
                name="usage_ledger_type",
                native_enum=False,
                create_constraint=True,
            ),
            primary_key=True,
        ),
        sa.Column("quantity", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("limit_soft", sa.BigInteger()),
        sa.Column("limit_hard", sa.BigInteger()),
        sa.CheckConstraint("quantity >= 0", name="usage_ledger_quantity_check"),
        sa.CheckConstraint(
            "limit_soft >= 0 AND limit_hard >= 0 AND "
            "(limit_soft IS NULL OR limit_hard IS NULL OR limit_soft <= limit_hard)",
            name="usage_ledger_limits_check",
        ),
    )
    op.execute("ALTER TABLE usage_ledger ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE usage_ledger FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY usage_ledger_tenant ON usage_ledger
        USING (
            dealer_id::text = current_setting('app.current_dealer', true)
            OR current_setting('app.is_platform_admin', true) = 'true'
        )
    """)


def downgrade() -> None:
    op.drop_table("usage_ledger")
