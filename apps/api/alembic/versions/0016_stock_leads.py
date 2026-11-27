"""used stock <-> leads: buyer requirements and per-lead share links

Revision ID: 0016
Revises: 0015

leads.hp_wanted / leads.budget_max feed deterministic matching against used stock.
lead_stock_links records what staff did for a lead+item pair (shared on WhatsApp, marked
interested / not interested) and whether the customer opened the public listing link.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"
STATUSES = ("shared", "interested", "not_interested")


def _fk(name: str, table: str, *, nullable: bool, ondelete: str = "CASCADE") -> sa.Column:
    return sa.Column(
        name, UUID(as_uuid=True), sa.ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable
    )


def upgrade() -> None:
    op.add_column("leads", sa.Column("hp_wanted", sa.SmallInteger()))
    op.add_column("leads", sa.Column("budget_max", sa.Numeric(12, 2)))
    op.create_check_constraint(
        "leads_hp_wanted_check", "leads", "hp_wanted IS NULL OR hp_wanted BETWEEN 10 AND 150"
    )
    op.create_check_constraint(
        "leads_budget_max_check", "leads", "budget_max IS NULL OR budget_max > 0"
    )

    now = sa.text("now()")
    op.create_table(
        "lead_stock_links",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        _fk("dealer_id", "dealers", nullable=False),
        _fk("lead_id", "leads", nullable=False),
        _fk("stock_id", "used_stock", nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("shared_at", sa.TIMESTAMP(timezone=True)),
        _fk("shared_by", "users", nullable=True, ondelete="SET NULL"),
        sa.Column("share_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_viewed_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("last_viewed_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("view_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=now),
        sa.CheckConstraint(
            "status IN (" + ",".join(f"'{s}'" for s in STATUSES) + ")",
            name="lead_stock_links_status_check",
        ),
        sa.CheckConstraint("share_count >= 0 AND view_count >= 0",
                           name="lead_stock_links_counts_check"),
        sa.UniqueConstraint("lead_id", "stock_id", name="lead_stock_links_pair_key"),
    )
    op.create_index("lead_stock_links_stock_idx", "lead_stock_links", ["dealer_id", "stock_id"])
    op.execute("ALTER TABLE lead_stock_links ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE lead_stock_links FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY lead_stock_links_tenant ON lead_stock_links FOR ALL
        USING ({TENANT} OR {ADMIN}) WITH CHECK ({TENANT} OR {ADMIN})
    """)


def downgrade() -> None:
    op.drop_table("lead_stock_links")
    op.drop_constraint("leads_budget_max_check", "leads", type_="check")
    op.drop_constraint("leads_hp_wanted_check", "leads", type_="check")
    op.drop_column("leads", "budget_max")
    op.drop_column("leads", "hp_wanted")
