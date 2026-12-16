from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


def _fk(table: str, *, nullable: bool, ondelete: str = "CASCADE"):
    return mapped_column(
        PGUUID(as_uuid=True), ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable
    )


class ServiceJob(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "service_jobs"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    customer_id: Mapped[UUID] = _fk("customers", nullable=False)
    job_no: Mapped[int] = mapped_column(Integer, nullable=False)
    job_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    tractor_model: Mapped[str] = mapped_column(String(200), nullable=False)
    registration_no: Mapped[str | None] = mapped_column(String(30))
    hour_meter: Mapped[int | None] = mapped_column(Integer)
    complaint: Mapped[str] = mapped_column(Text, nullable=False)
    work_done: Mapped[str | None] = mapped_column(Text)
    assigned_user_id: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")
    promised_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    estimate_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    final_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    amount_paid: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    ready_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    cancelled_reason: Mapped[str | None] = mapped_column(Text)
    next_service_due_on: Mapped[date | None] = mapped_column(Date)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    next_service_due_hours: Mapped[int | None] = mapped_column(Integer)


class ServiceJobLine(UUIDPKMixin, Base):
    """Job card line: part / labour / other, qty x unit price."""

    __tablename__ = "service_job_lines"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    job_id: Mapped[UUID] = _fk("service_jobs", nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    part_no: Mapped[str | None] = mapped_column(String(50))
    qty: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )


class CustomerDue(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "customer_dues"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    customer_id: Mapped[UUID] = _fk("customers", nullable=False)
    service_job_id: Mapped[UUID | None] = _fk("service_jobs", nullable=True, ondelete="SET NULL")
    stock_id: Mapped[UUID | None] = _fk("used_stock", nullable=True, ondelete="SET NULL")
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    assigned_user_id: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")
    promised_on: Mapped[date | None] = mapped_column(Date)
    disputed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_contact_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    write_off_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")
    # recovery agent columns (migration 0020)
    last_nudge_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    nudge_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    write_off_candidate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class DuePayment(UUIDPKMixin, Base):
    __tablename__ = "due_payments"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    due_id: Mapped[UUID] = _fk("customer_dues", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(100))
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    recorded_by: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )
