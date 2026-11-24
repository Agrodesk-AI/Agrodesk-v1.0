"""used tractor / implement inventory

Revision ID: 0014
Revises: 0013

Dealer used stock (design v2 §1.1 "used-inventory"). Photos live in object
storage (local disk adapter for now); the DB keeps only keys + dimensions.
Purchase price is dealer-internal and only shown to owners.

status: available -> reserved -> sold
        available | reserved -> withdrawn -> available
        reserved -> available (release)
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"
KINDS = ("tractor", "implement")
CONDITIONS = ("excellent", "good", "fair", "needs_work")
STATUSES = ("available", "reserved", "sold", "withdrawn")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN (" + ",".join(f"'{v}'" for v in values) + ")"


def _fk(name: str, table: str, *, nullable: bool, ondelete: str = "CASCADE") -> sa.Column:
    return sa.Column(
        name, UUID(as_uuid=True), sa.ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable
    )


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY {table}_tenant ON {table} FOR ALL
        USING ({TENANT} OR {ADMIN}) WITH CHECK ({TENANT} OR {ADMIN})
    """)


def upgrade() -> None:
    now = sa.text("now()")
    op.create_table(
        "used_stock",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        _fk("dealer_id", "dealers", nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("brand", sa.String(100), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("year", sa.SmallInteger()),
        sa.Column("hours", sa.Integer()),
        sa.Column("hp", sa.SmallInteger()),
        sa.Column("registration_no", sa.String(30)),
        sa.Column("condition", sa.String(20), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("asking_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("purchase_price", sa.Numeric(12, 2)),
        sa.Column("acquired_on", sa.Date(), nullable=False, server_default=sa.text("CURRENT_DATE")),
        sa.Column("status", sa.String(20), nullable=False, server_default="available"),
        _fk("reserved_customer_id", "customers", nullable=True, ondelete="SET NULL"),
        sa.Column("reserved_until", sa.Date()),
        _fk("sold_customer_id", "customers", nullable=True, ondelete="SET NULL"),
        sa.Column("sold_price", sa.Numeric(12, 2)),
        sa.Column("sold_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("withdrawn_reason", sa.Text()),
        _fk("created_by", "users", nullable=True, ondelete="SET NULL"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=now),
        sa.CheckConstraint(_in("kind", KINDS), name="used_stock_kind_check"),
        sa.CheckConstraint(_in("condition", CONDITIONS), name="used_stock_condition_check"),
        sa.CheckConstraint(_in("status", STATUSES), name="used_stock_status_check"),
        sa.CheckConstraint(
            "asking_price > 0 AND (purchase_price IS NULL OR purchase_price >= 0)"
            " AND (sold_price IS NULL OR sold_price > 0)",
            name="used_stock_prices_check",
        ),
        sa.CheckConstraint(
            "(year IS NULL OR year BETWEEN 1960 AND 2100) AND (hours IS NULL OR hours >= 0)"
            " AND (hp IS NULL OR hp BETWEEN 1 AND 300)",
            name="used_stock_specs_check",
        ),
        sa.CheckConstraint(
            "status <> 'reserved' OR reserved_customer_id IS NOT NULL",
            name="used_stock_reserved_check",
        ),
        sa.CheckConstraint(
            "status <> 'sold' OR (sold_price IS NOT NULL AND sold_at IS NOT NULL)",
            name="used_stock_sold_check",
        ),
        sa.CheckConstraint(
            "status <> 'withdrawn' OR withdrawn_reason IS NOT NULL",
            name="used_stock_withdrawn_check",
        ),
    )
    op.create_index("used_stock_board_idx", "used_stock", ["dealer_id", "status", "acquired_on"])
    _rls("used_stock")

    op.create_table(
        "stock_photos",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        _fk("dealer_id", "dealers", nullable=False),
        _fk("stock_id", "used_stock", nullable=False),
        sa.Column("storage_key", sa.String(200), nullable=False, unique=True),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("bytes", sa.Integer(), nullable=False),
        sa.Column("sort", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=now),
    )
    op.create_index("stock_photos_stock_idx", "stock_photos", ["stock_id", "sort"])
    _rls("stock_photos")

    # balance left after a used sale becomes a due; one per stock item
    op.add_column(
        "customer_dues", _fk("stock_id", "used_stock", nullable=True, ondelete="SET NULL")
    )
    op.create_index(
        "customer_dues_stock_key",
        "customer_dues",
        ["stock_id"],
        unique=True,
        postgresql_where=sa.text("stock_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS customer_dues_stock_key")
    op.execute("ALTER TABLE customer_dues DROP COLUMN IF EXISTS stock_id")
    for table in ("stock_photos", "used_stock"):
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant ON {table}")
        op.drop_table(table)
