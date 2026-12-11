"""Mitra agent: agent_runs, leads.needs_human, dealers.agent_enabled

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels = None
depends_on = None

_OUTCOMES = ("replied", "handoff", "opted_out", "skipped", "disabled", "superseded")


def upgrade() -> None:
    op.add_column(
        "leads",
        sa.Column("needs_human", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "dealers",
        sa.Column("agent_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    outcomes = ",".join(f"'{o}'" for o in _OUTCOMES)
    op.create_table(
        "agent_runs",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id", UUID(as_uuid=True), sa.ForeignKey("customers.id", ondelete="SET NULL")
        ),
        sa.Column("lead_id", UUID(as_uuid=True), sa.ForeignKey("leads.id", ondelete="SET NULL")),
        sa.Column(
            "trigger_message_id",
            UUID(as_uuid=True),
            sa.ForeignKey("messages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("intent", sa.String(40)),
        sa.Column("prompt_version", sa.String(40)),
        sa.Column("model", sa.String(80)),
        sa.Column("tokens_in", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Numeric(10, 6), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("trace", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(f"outcome IN ({outcomes})", name="agent_runs_outcome_check"),
        sa.UniqueConstraint("trigger_message_id", name="agent_runs_trigger_message_key"),
    )
    op.create_index("agent_runs_dealer_created_idx", "agent_runs", ["dealer_id", "created_at"])

    op.execute("ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE agent_runs FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY agent_runs_tenant_read ON agent_runs FOR SELECT
        USING (
            dealer_id::text = current_setting('app.current_dealer', true)
            OR current_setting('app.is_platform_admin', true) = 'true'
        )
    """)
    op.execute("""
        CREATE POLICY agent_runs_tenant_write ON agent_runs FOR ALL
        USING (
            dealer_id::text = current_setting('app.current_dealer', true)
            OR current_setting('app.is_platform_admin', true) = 'true'
        )
        WITH CHECK (
            dealer_id::text = current_setting('app.current_dealer', true)
            OR current_setting('app.is_platform_admin', true) = 'true'
        )
    """)


def downgrade() -> None:
    op.drop_table("agent_runs")
    op.drop_column("dealers", "agent_enabled")
    op.drop_column("leads", "needs_human")
