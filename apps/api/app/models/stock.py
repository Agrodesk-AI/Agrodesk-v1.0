from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    TIMESTAMP,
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


class UsedStock(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "used_stock"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    brand: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    hours: Mapped[int | None] = mapped_column(Integer)
    hp: Mapped[int | None] = mapped_column(SmallInteger)
    registration_no: Mapped[str | None] = mapped_column(String(30))
    condition: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    remarks: Mapped[str | None] = mapped_column(Text)
    asking_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    acquired_on: Mapped[date] = mapped_column(
        Date, nullable=False, server_default=func.current_date()
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="available")
    reserved_customer_id: Mapped[UUID | None] = _fk("customers", nullable=True, ondelete="SET NULL")
    reserved_until: Mapped[date | None] = mapped_column(Date)
    sold_customer_id: Mapped[UUID | None] = _fk("customers", nullable=True, ondelete="SET NULL")
    sold_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    sold_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    withdrawn_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")


class StockPhoto(UUIDPKMixin, Base):
    __tablename__ = "stock_photos"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    stock_id: Mapped[UUID] = _fk("used_stock", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sort: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )


class LeadStockLink(UUIDPKMixin, TimestampMixin, Base):
    """What staff did for one lead + stock item (share / interest) and listing opens."""

    __tablename__ = "lead_stock_links"

    dealer_id: Mapped[UUID] = _fk("dealers", nullable=False)
    lead_id: Mapped[UUID] = _fk("leads", nullable=False)
    stock_id: Mapped[UUID] = _fk("used_stock", nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # shared|interested|not_interested
    shared_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    shared_by: Mapped[UUID | None] = _fk("users", nullable=True, ondelete="SET NULL")
    share_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_viewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    last_viewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revoked_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
