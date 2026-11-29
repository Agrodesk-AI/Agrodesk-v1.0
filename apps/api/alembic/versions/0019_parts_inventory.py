"""parts inventory — per-dealer spare-parts stock tracking

Revision ID: 0019
Revises: 0018

parts_inventory: part_no unique per dealer, qty_on_hand, min_qty reorder level, unit/cost price.
Auto-deduction happens in application code when a job card line references a matching part_no.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"


def upgrade() -> None:
    op.create_table(
        "parts_inventory",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "dealer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dealers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("part_no", sa.String(50), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("cost_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("qty_on_hand", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("min_qty", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("dealer_id", "part_no", name="uq_parts_inventory_dealer_part"),
        sa.CheckConstraint("qty_on_hand >= 0", name="ck_parts_qty_non_negative"),
        sa.CheckConstraint("min_qty >= 0", name="ck_parts_min_qty_non_negative"),
        sa.CheckConstraint("unit_price >= 0", name="ck_parts_unit_price_non_negative"),
    )
    op.create_index("ix_parts_inventory_dealer", "parts_inventory", ["dealer_id"])

    op.execute("ALTER TABLE parts_inventory ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE parts_inventory FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY parts_inventory_tenant ON parts_inventory
        USING ({TENANT} OR {ADMIN})
    """)
    op.execute(f"""
        CREATE POLICY parts_inventory_insert ON parts_inventory
        FOR INSERT WITH CHECK ({TENANT} OR {ADMIN})
    """)


def downgrade() -> None:
    op.drop_table("parts_inventory")
