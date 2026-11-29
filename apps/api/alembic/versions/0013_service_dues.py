"""service job cards + dues ledger

Revision ID: 0013
Revises: 0012

Dealer-mode service and recovery (design v2 §1.1). Money never moves through
Agrodesk (design v1 trade-off 11): dues are a ledger the dealer keeps, and
payments are recorded by hand after the customer pays the dealer directly.

- service_jobs: job card per tractor visit; state machine
  open -> in_progress -> ready -> delivered (or cancelled from any open state).
- customer_dues + due_payments: balance owed and the payments against it.
  `balance` is maintained by the service; a CHECK keeps it in [0, amount].
- tasks gain service_job_id / due_id so service reminders and recovery
  follow-ups land on the same Today list as lead follow-ups.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"

JOB_TYPES = ("free_service", "paid_service", "warranty", "repair", "breakdown")
JOB_STATUSES = ("open", "in_progress", "ready", "delivered", "cancelled")
DUE_KINDS = ("tractor_balance", "service_bill", "parts", "implement", "other")
DUE_STATUSES = ("open", "settled", "written_off")
PAY_MODES = ("cash", "upi", "cheque", "bank", "other")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN (" + ",".join(f"'{v}'" for v in values) + ")"


def _uuid_pk() -> sa.Column:
    return sa.Column(
        "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def _fk(name: str, table: str, *, nullable: bool, ondelete: str = "CASCADE") -> sa.Column:
    return sa.Column(
        name, UUID(as_uuid=True), sa.ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable
    )


def _timestamps() -> list[sa.Column]:
    return [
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
    ]


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY {table}_tenant ON {table} FOR ALL
        USING ({TENANT} OR {ADMIN}) WITH CHECK ({TENANT} OR {ADMIN})
    """)


def upgrade() -> None:
    op.create_table(
        "service_jobs",
        _uuid_pk(),
        _fk("dealer_id", "dealers", nullable=False),
        _fk("customer_id", "customers", nullable=False),
        sa.Column("job_no", sa.Integer(), nullable=False),
        sa.Column("job_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("tractor_model", sa.String(200), nullable=False),
        sa.Column("registration_no", sa.String(30)),
        sa.Column("hour_meter", sa.Integer()),
        sa.Column("complaint", sa.Text(), nullable=False),
        sa.Column("work_done", sa.Text()),
        _fk("assigned_user_id", "users", nullable=True, ondelete="SET NULL"),
        sa.Column("promised_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("estimate_amount", sa.Numeric(12, 2)),
        sa.Column("final_amount", sa.Numeric(12, 2)),
        sa.Column("amount_paid", sa.Numeric(12, 2)),
        sa.Column("ready_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("delivered_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("cancelled_reason", sa.Text()),
        sa.Column("next_service_due_on", sa.Date()),
        sa.Column("reminder_sent_at", sa.TIMESTAMP(timezone=True)),
        *_timestamps(),
        sa.UniqueConstraint("dealer_id", "job_no", name="service_jobs_dealer_job_no_key"),
        sa.CheckConstraint(_in("job_type", JOB_TYPES), name="service_jobs_type_check"),
        sa.CheckConstraint(_in("status", JOB_STATUSES), name="service_jobs_status_check"),
        sa.CheckConstraint(
            "hour_meter IS NULL OR hour_meter >= 0", name="service_jobs_hours_check"
        ),
        sa.CheckConstraint(
            "(estimate_amount IS NULL OR estimate_amount >= 0)"
            " AND (final_amount IS NULL OR final_amount >= 0)"
            " AND (amount_paid IS NULL OR amount_paid >= 0)",
            name="service_jobs_amounts_check",
        ),
        sa.CheckConstraint(
            "status <> 'delivered' OR (delivered_at IS NOT NULL AND final_amount IS NOT NULL)",
            name="service_jobs_delivered_check",
        ),
        sa.CheckConstraint(
            "status <> 'cancelled' OR cancelled_reason IS NOT NULL",
            name="service_jobs_cancelled_check",
        ),
    )
    op.create_index("service_jobs_board_idx", "service_jobs", ["dealer_id", "status"])
    op.create_index("service_jobs_customer_idx", "service_jobs", ["customer_id"])
    op.create_index(
        "service_jobs_reminder_idx",
        "service_jobs",
        ["next_service_due_on"],
        postgresql_where=sa.text("reminder_sent_at IS NULL AND next_service_due_on IS NOT NULL"),
    )
    _rls("service_jobs")

    op.create_table(
        "customer_dues",
        _uuid_pk(),
        _fk("dealer_id", "dealers", nullable=False),
        _fk("customer_id", "customers", nullable=False),
        _fk("service_job_id", "service_jobs", nullable=True, ondelete="SET NULL"),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("balance", sa.Numeric(12, 2), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        _fk("assigned_user_id", "users", nullable=True, ondelete="SET NULL"),
        sa.Column("promised_on", sa.Date()),
        sa.Column("disputed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_contact_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("closed_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("write_off_reason", sa.Text()),
        _fk("created_by", "users", nullable=True, ondelete="SET NULL"),
        *_timestamps(),
        sa.CheckConstraint(_in("kind", DUE_KINDS), name="customer_dues_kind_check"),
        sa.CheckConstraint(_in("status", DUE_STATUSES), name="customer_dues_status_check"),
        sa.CheckConstraint("amount > 0", name="customer_dues_amount_check"),
        sa.CheckConstraint(
            "balance >= 0 AND balance <= amount", name="customer_dues_balance_check"
        ),
        sa.CheckConstraint(
            "status <> 'settled' OR balance = 0", name="customer_dues_settled_check"
        ),
        sa.CheckConstraint(
            "status <> 'written_off' OR write_off_reason IS NOT NULL",
            name="customer_dues_write_off_check",
        ),
    )
    op.create_index("customer_dues_open_idx", "customer_dues", ["dealer_id", "status", "due_on"])
    op.create_index("customer_dues_customer_idx", "customer_dues", ["customer_id"])
    # one auto-created bill per service job
    op.create_index(
        "customer_dues_job_key",
        "customer_dues",
        ["service_job_id"],
        unique=True,
        postgresql_where=sa.text("service_job_id IS NOT NULL"),
    )
    _rls("customer_dues")

    op.create_table(
        "due_payments",
        _uuid_pk(),
        _fk("dealer_id", "dealers", nullable=False),
        _fk("due_id", "customer_dues", nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(100)),
        sa.Column("received_on", sa.Date(), nullable=False),
        _fk("recorded_by", "users", nullable=True, ondelete="SET NULL"),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("amount > 0", name="due_payments_amount_check"),
        sa.CheckConstraint(_in("mode", PAY_MODES), name="due_payments_mode_check"),
    )
    op.create_index("due_payments_due_idx", "due_payments", ["due_id"])
    _rls("due_payments")

    op.add_column("tasks", _fk("service_job_id", "service_jobs", nullable=True))
    op.add_column("tasks", _fk("due_id", "customer_dues", nullable=True))
    op.create_check_constraint(
        "tasks_one_subject",
        "tasks",
        "num_nonnulls(lead_id, service_job_id, due_id) <= 1",
    )


def downgrade() -> None:
    op.drop_constraint("tasks_one_subject", "tasks", type_="check")
    op.drop_column("tasks", "due_id")
    op.drop_column("tasks", "service_job_id")
    for table in ("due_payments", "customer_dues", "service_jobs"):
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant ON {table}")
        op.drop_table(table)
