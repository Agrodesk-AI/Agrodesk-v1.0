"""Mitra agent plumbing (E8 M1): agent_runs, lead hand-off flag, dealer kill switch

Revision ID: 0011
Revises: 0010

Design §3.4 / §3.7. `agent_runs` is both the durable job queue for the agent
worker (status='queued', at most one queued run per conversation so a burst of
inbound messages becomes one run) and the audit log (prompt version, model,
tokens, cost, latency, outcome). Tenant RLS like every dealer table.
`leads.needs_human` marks a lead the agent must not answer. `dealers.agent_enabled`
is the per-dealer kill switch (off by default: a dealer opts in).
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels = None
depends_on = None

_OLD_SOURCES = ("facebook", "walk_in", "referral", "oem", "other", "agrodesk_guide")
_NEW_SOURCES = _OLD_SOURCES + ("whatsapp",)
_AGENTS = ("mitra",)
_STATUSES = ("queued", "running", "succeeded", "handoff", "failed", "skipped")
TENANT = (
    "dealer_id::text = current_setting('app.current_dealer', true) "
    "OR current_setting('app.is_platform_admin', true) = 'true'"
)


def _in(values: tuple[str, ...]) -> str:
    return ",".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.drop_constraint("leads_source_check", "leads", type_="check")
    op.create_check_constraint("leads_source_check", "leads", f"source IN ({_in(_NEW_SOURCES)})")
    op.add_column(
        "leads",
        sa.Column("needs_human", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "dealers",
        sa.Column("agent_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )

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
        sa.Column("lead_id", UUID(as_uuid=True), sa.ForeignKey("leads.id", ondelete="SET NULL")),
        sa.Column(
            "conversation_id",
            UUID(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "trigger_message_id",
            UUID(as_uuid=True),
            sa.ForeignKey("messages.id", ondelete="SET NULL"),
        ),
        sa.Column("agent", sa.String(20), nullable=False, server_default="mitra"),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("prompt_version", sa.String(40)),
        sa.Column("model", sa.String(60)),
        sa.Column("tokens_in", sa.Integer()),
        sa.Column("tokens_out", sa.Integer()),
        sa.Column("cost_usd", sa.Numeric(12, 6)),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("outcome", sa.String(40)),
        sa.Column("guard_trips", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("trace", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("error", sa.Text()),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("finished_at", sa.TIMESTAMP(timezone=True)),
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
        sa.CheckConstraint(f"agent IN ({_in(_AGENTS)})", name="agent_runs_agent_check"),
        sa.CheckConstraint(f"status IN ({_in(_STATUSES)})", name="agent_runs_status_check"),
    )
    # One queued run per conversation: later inbound messages fold into it.
    op.create_index(
        "agent_runs_one_queued_per_conversation",
        "agent_runs",
        ["conversation_id"],
        unique=True,
        postgresql_where=sa.text("status = 'queued'"),
    )
    op.create_index("agent_runs_status_created", "agent_runs", ["status", "created_at"])
    op.create_index("agent_runs_lead", "agent_runs", ["dealer_id", "lead_id", "created_at"])

    op.execute("ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE agent_runs FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY agent_runs_tenant_read ON agent_runs FOR SELECT USING ({TENANT})")
    op.execute(
        f"CREATE POLICY agent_runs_tenant_write ON agent_runs FOR ALL "
        f"USING ({TENANT}) WITH CHECK ({TENANT})"
    )


def downgrade() -> None:
    op.drop_table("agent_runs")
    op.drop_column("dealers", "agent_enabled")
    op.drop_column("leads", "needs_human")
    op.execute("DELETE FROM leads WHERE source = 'whatsapp'")
    op.drop_constraint("leads_source_check", "leads", type_="check")
    op.create_check_constraint("leads_source_check", "leads", f"source IN ({_in(_OLD_SOURCES)})")
