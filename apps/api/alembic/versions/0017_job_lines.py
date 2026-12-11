"""service job card line items, discount, hour-based next service

Revision ID: 0017
Revises: 0016

service_job_lines: parts / labour / other with qty x unit price. Once a job has lines its
final bill is computed from them (minus service_jobs.discount_amount). Not a GST tax invoice.
service_jobs.next_service_due_hours: next service at an hour-meter reading.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"


def _fk(name: str, table: str, *, nullable: bool, ondelete: str = "CASCADE") -> sa.Column:
    return sa.Column(
        name, UUID(as_uuid=True), sa.ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable
    )


def upgrade() -> None:
    op.add_column(
        "service_jobs",
        sa.Column("discount_amount", sa.Numeric(12, 2), nullable=False, server_default="0"),
    )
    op.add_column("service_jobs", sa.Column("next_service_due_hours", sa.Integer()))
    op.create_check_constraint(
        "service_jobs_discount_check", "service_jobs", "discount_amount >= 0"
    )
    op.create_check_constraint(
        "service_jobs_next_hours_check",
        "service_jobs",
        "next_service_due_hours IS NULL OR next_service_due_hours > 0",
    )

    op.create_table(
        "service_job_lines",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        _fk("dealer_id", "dealers", nullable=False),
        _fk("job_id", "service_jobs", nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("part_no", sa.String(50)),
        sa.Column("qty", sa.Numeric(10, 2), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("sort", sa.Integer(), nullable=False, server_default="0"),
        _fk("created_by", "users", nullable=True, ondelete="SET NULL"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "kind IN ('part','labour','other')", name="service_job_lines_kind_check"
        ),
        sa.CheckConstraint("qty > 0 AND qty <= 9999", name="service_job_lines_qty_check"),
        sa.CheckConstraint("unit_price >= 0", name="service_job_lines_price_check"),
    )
    op.create_index("service_job_lines_job_idx", "service_job_lines", ["dealer_id", "job_id"])
    op.execute("ALTER TABLE service_job_lines ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE service_job_lines FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY service_job_lines_tenant ON service_job_lines FOR ALL
        USING ({TENANT} OR {ADMIN}) WITH CHECK ({TENANT} OR {ADMIN})
    """)


def downgrade() -> None:
    op.drop_table("service_job_lines")
    op.drop_constraint("service_jobs_next_hours_check", "service_jobs", type_="check")
    op.drop_constraint("service_jobs_discount_check", "service_jobs", type_="check")
    op.drop_column("service_jobs", "next_service_due_hours")
    op.drop_column("service_jobs", "discount_amount")
