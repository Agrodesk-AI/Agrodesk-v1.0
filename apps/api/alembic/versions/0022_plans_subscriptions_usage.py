"""plans, subscriptions, and usage tracking tables; extend dealers for onboarding + billing

Revision ID: 0022
Revises: 0021
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- plans ---
    op.create_table(
        "plans",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("price_monthly", sa.Integer, nullable=False, default=0),
        sa.Column("price_yearly", sa.Integer, nullable=False, default=0),
        sa.Column("limits", JSONB, nullable=False, server_default="{}"),
        sa.Column("features", JSONB, nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("sort_order", sa.SmallInteger, nullable=False, server_default="0"),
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

    # --- subscriptions ---
    op.create_table(
        "subscriptions",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("plan_id", UUID(as_uuid=True), sa.ForeignKey("plans.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("billing_cycle", sa.String(10), nullable=False, server_default="monthly"),
        sa.Column("razorpay_subscription_id", sa.String(100)),
        sa.Column("razorpay_customer_id", sa.String(100)),
        sa.Column("current_period_start", sa.TIMESTAMP(timezone=True)),
        sa.Column("current_period_end", sa.TIMESTAMP(timezone=True)),
        sa.Column("trial_ends_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("cancelled_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("paused_at", sa.TIMESTAMP(timezone=True)),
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

    # --- usage_counters (current period, reset monthly) ---
    op.create_table(
        "usage_counters",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(50), nullable=False),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("limit_value", sa.Integer),
        sa.Column("warning_sent", sa.Boolean, nullable=False, server_default="false"),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("dealer_id", "metric", "period", name="uq_usage_dealer_metric_period"),
    )

    # --- usage_events (audit trail for billing) ---
    op.create_table(
        "usage_events",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(50), nullable=False),
        sa.Column("delta", sa.Integer, nullable=False, server_default="1"),
        sa.Column("source", sa.String(50)),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_usage_events_dealer_metric", "usage_events", ["dealer_id", "metric", "created_at"]
    )

    # --- farmer_usage_counters ---
    op.create_table(
        "farmer_usage_counters",
        sa.Column(
            "id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True
        ),
        sa.Column(
            "farmer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("farmers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric", sa.String(50), nullable=False),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("limit_value", sa.Integer),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("farmer_id", "metric", "period", name="uq_farmer_usage_metric_period"),
    )

    # --- extend dealers table for onboarding + billing ---
    op.add_column("dealers", sa.Column("business_type", sa.String(30), server_default="authorized"))
    op.add_column("dealers", sa.Column("gst_number", sa.String(15)))
    op.add_column("dealers", sa.Column("address", sa.Text))
    op.add_column("dealers", sa.Column("onboarding_status", sa.String(20), server_default="active"))
    op.add_column("dealers", sa.Column("onboarding_completed_at", sa.TIMESTAMP(timezone=True)))
    op.add_column("dealers", sa.Column("setup_checklist", JSONB, server_default="{}"))
    # WhatsApp BSP (Gupshup)
    op.add_column("dealers", sa.Column("wa_provider", sa.String(20), server_default="agrodesk"))
    op.add_column("dealers", sa.Column("gupshup_app_id", sa.String(100)))
    op.add_column("dealers", sa.Column("gupshup_api_key", sa.Text))
    op.add_column("dealers", sa.Column("waba_id", sa.String(100)))
    op.add_column("dealers", sa.Column("waba_phone_number_id", sa.String(100)))


def downgrade() -> None:
    op.drop_column("dealers", "waba_phone_number_id")
    op.drop_column("dealers", "waba_id")
    op.drop_column("dealers", "gupshup_api_key")
    op.drop_column("dealers", "gupshup_app_id")
    op.drop_column("dealers", "wa_provider")
    op.drop_column("dealers", "setup_checklist")
    op.drop_column("dealers", "onboarding_completed_at")
    op.drop_column("dealers", "onboarding_status")
    op.drop_column("dealers", "address")
    op.drop_column("dealers", "gst_number")
    op.drop_column("dealers", "business_type")
    op.drop_index("ix_usage_events_dealer_metric", table_name="usage_events")
    op.drop_table("farmer_usage_counters")
    op.drop_table("usage_events")
    op.drop_table("usage_counters")
    op.drop_table("subscriptions")
    op.drop_table("plans")
