"""dealer agent config, platform guardrails, feedback and prompt versioning tables

Revision ID: 0023
Revises: 0022
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- dealer_agent_config (per-dealer per-agent persona + guardrails) ---
    op.create_table(
        "dealer_agent_config",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_type", sa.String(30), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default="false"),
        # Persona
        sa.Column("display_name", sa.String(100)),
        sa.Column("avatar_url", sa.String(500)),
        sa.Column("tagline", sa.String(200)),
        sa.Column("greeting_template", sa.Text),
        sa.Column("language_preference", sa.String(10), server_default="hi"),
        sa.Column("tone", sa.String(30), server_default="professional"),
        # Guardrails — KB visibility
        sa.Column("hidden_kb_doc_ids", JSONB, server_default="[]"),
        sa.Column("internal_only_doc_ids", JSONB, server_default="[]"),
        sa.Column("price_visibility", sa.String(20), server_default="show"),
        sa.Column("stock_visibility", sa.String(20), server_default="all"),
        sa.Column("competitor_policy", sa.String(20), server_default="redirect"),
        # Guardrails — behavior
        sa.Column("blocked_topics", JSONB, server_default="[]"),
        sa.Column("sensitive_topics", JSONB, server_default="[]"),
        sa.Column("handoff_keywords", JSONB, server_default="[]"),
        sa.Column("max_turns_before_handoff", sa.Integer, server_default="10"),
        sa.Column("negotiation_style", sa.String(20), server_default="redirect"),
        sa.Column("followup_level", sa.String(10), server_default="moderate"),
        sa.Column("auto_discount_policy", sa.String(20), server_default="never"),
        sa.Column("discount_range_pct", sa.SmallInteger, server_default="0"),
        # Voice (Pipecat + Sarvam)
        sa.Column("voice_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("voice_language", sa.String(10), server_default="hi"),
        sa.Column("tts_voice_id", sa.String(100)),
        sa.Column("call_disclaimer_text", sa.Text),
        sa.Column("max_call_duration_sec", sa.Integer, server_default="300"),
        # Auto-assign
        sa.Column("auto_assign_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("auto_assign_schedule", JSONB),
        sa.Column("max_auto_calls_per_day", sa.Integer, server_default="20"),
        sa.Column("cool_off_hours", sa.Integer, server_default="24"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("dealer_id", "agent_type", name="uq_dealer_agent_type"),
    )

    # --- platform_guardrails (Agrodesk-managed, non-overridable) ---
    op.create_table(
        "platform_guardrails",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text),
        sa.Column("rule_type", sa.String(20), nullable=False),
        sa.Column("rule_config", JSONB, nullable=False, server_default="{}"),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # --- agent_feedback (dealer rates/edits agent responses) ---
    op.create_table(
        "agent_feedback",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_type", sa.String(30), nullable=False),
        sa.Column("conversation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("message_id", UUID(as_uuid=True), nullable=False),
        sa.Column("rating", sa.SmallInteger),
        sa.Column("dealer_edit", sa.Text),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_agent_feedback_dealer", "agent_feedback", ["dealer_id", "agent_type", "created_at"]
    )

    # --- dealer_agent_examples (few-shot bank per dealer) ---
    op.create_table(
        "dealer_agent_examples",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_type", sa.String(30), nullable=False),
        sa.Column("customer_message", sa.Text, nullable=False),
        sa.Column("ideal_response", sa.Text, nullable=False),
        sa.Column("context_tags", JSONB, server_default="[]"),
        sa.Column("source", sa.String(20), server_default="manual"),
        sa.Column("active", sa.Boolean, server_default="true"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # --- agent_prompt_versions (A/B test prompts) ---
    op.create_table(
        "agent_prompt_versions",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column("agent_type", sa.String(30), nullable=False),
        sa.Column("version", sa.String(10), nullable=False),
        sa.Column("system_prompt", sa.Text, nullable=False),
        sa.Column("change_notes", sa.Text),
        sa.Column("is_active", sa.Boolean, server_default="false"),
        sa.Column("is_candidate", sa.Boolean, server_default="false"),
        sa.Column("traffic_pct", sa.SmallInteger, server_default="0"),
        sa.Column("positive_rate", sa.Float),
        sa.Column("total_conversations", sa.Integer, server_default="0"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("agent_type", "version", name="uq_agent_prompt_version"),
    )

    # --- extend kb_documents for agent visibility guardrails ---
    op.add_column(
        "kb_documents",
        sa.Column("agent_visible", sa.Boolean, server_default="true", nullable=False),
    )
    op.add_column(
        "kb_documents",
        sa.Column("internal_only", sa.Boolean, server_default="false", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("kb_documents", "internal_only")
    op.drop_column("kb_documents", "agent_visible")
    op.drop_table("agent_prompt_versions")
    op.drop_table("dealer_agent_examples")
    op.drop_index("ix_agent_feedback_dealer", table_name="agent_feedback")
    op.drop_table("agent_feedback")
    op.drop_table("platform_guardrails")
    op.drop_table("dealer_agent_config")
