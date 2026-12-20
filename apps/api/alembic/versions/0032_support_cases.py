"""Customer support cases and event timeline (AGT-09/10).

support_cases: one row per customer support request (complaint, service request, parts
inquiry, callback, general) owned by a dealer; support_case_events is the append-only
timeline shared by the farmer web chat and the dealer support inbox.

Both tables are dealer-scoped with RLS (same pattern as parts_inventory). Farmer-side
access goes through the support service, which resolves the signed-in account's phone to
its own `customers` rows and never trusts a dealer id from the request.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"

CATEGORIES = ("complaint", "service_request", "parts_inquiry", "general", "callback")
STATUSES = ("open", "in_progress", "waiting_customer", "resolved", "closed")
PRIORITIES = ("low", "normal", "high", "urgent")
ACTORS = ("customer", "staff", "system")
EVENT_TYPES = (
    "created",
    "acknowledged",
    "triaged",
    "assigned",
    "taken_over",
    "status_changed",
    "staff_reply",
    "customer_message",
    "resolved",
    "reopened",
)


def _in(values: tuple[str, ...]) -> str:
    return ",".join(f"'{v}'" for v in values)


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY {table}_tenant ON {table} USING ({TENANT} OR {ADMIN})")
    op.execute(
        f"CREATE POLICY {table}_insert ON {table} FOR INSERT WITH CHECK ({TENANT} OR {ADMIN})"
    )


def upgrade() -> None:
    op.create_table(
        "support_cases",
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
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("case_no", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False, server_default="web"),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("priority", sa.String(10), nullable=False, server_default="normal"),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column(
            "service_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey("service_jobs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("part_query", sa.String(200), nullable=True),
        sa.Column(
            "assigned_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("needs_human", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("idempotency_key", sa.String(200), nullable=True),
        sa.Column(
            "acknowledged_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("first_response_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("closed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("dealer_id", "case_no", name="support_cases_dealer_case_no_key"),
        sa.UniqueConstraint(
            "dealer_id", "idempotency_key", name="support_cases_dealer_idempotency_key"
        ),
        sa.CheckConstraint(f"category IN ({_in(CATEGORIES)})", name="support_cases_category_check"),
        sa.CheckConstraint(f"status IN ({_in(STATUSES)})", name="support_cases_status_check"),
        sa.CheckConstraint(f"priority IN ({_in(PRIORITIES)})", name="support_cases_priority_check"),
        sa.CheckConstraint("case_no > 0", name="support_cases_case_no_check"),
    )
    op.create_index("ix_support_cases_dealer_status", "support_cases", ["dealer_id", "status"])
    op.create_index(
        "ix_support_cases_dealer_customer", "support_cases", ["dealer_id", "customer_id"]
    )
    op.create_index("ix_support_cases_assigned", "support_cases", ["assigned_user_id"])
    _rls("support_cases")

    op.create_table(
        "support_case_events",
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
            "case_id",
            UUID(as_uuid=True),
            sa.ForeignKey("support_cases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("actor_id", UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(200), nullable=True),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("case_id", "idempotency_key", name="support_case_events_case_key_key"),
        sa.CheckConstraint(f"type IN ({_in(EVENT_TYPES)})", name="support_case_events_type_check"),
        sa.CheckConstraint(
            f"actor_type IN ({_in(ACTORS)})", name="support_case_events_actor_type_check"
        ),
    )
    op.create_index(
        "ix_support_case_events_case_created", "support_case_events", ["case_id", "created_at"]
    )
    op.create_index("ix_support_case_events_dealer", "support_case_events", ["dealer_id"])
    _rls("support_case_events")


def downgrade() -> None:
    op.drop_table("support_case_events")
    op.drop_table("support_cases")
