from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.service import CustomerRef, MoneyOut

Kind = Literal["tractor", "implement"]
Condition = Literal["excellent", "good", "fair", "needs_work"]
Price = Field(gt=0, max_digits=12, decimal_places=2)


class StockCreateIn(BaseModel):
    kind: Kind = "tractor"
    brand: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=100)
    year: int | None = Field(default=None, ge=1960, le=2100)
    hours: int | None = Field(default=None, ge=0, le=100000)
    hp: int | None = Field(default=None, ge=1, le=300)
    registration_no: str | None = Field(default=None, max_length=30)
    condition: Condition = "good"
    description: str | None = Field(default=None, max_length=2000)
    remarks: str | None = Field(default=None, max_length=2000)
    asking_price: Decimal = Price
    purchase_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    acquired_on: date | None = None


class StockUpdateIn(BaseModel):
    brand: str | None = Field(default=None, min_length=1, max_length=100)
    model: str | None = Field(default=None, min_length=1, max_length=100)
    year: int | None = Field(default=None, ge=1960, le=2100)
    hours: int | None = Field(default=None, ge=0, le=100000)
    hp: int | None = Field(default=None, ge=1, le=300)
    registration_no: str | None = Field(default=None, max_length=30)
    condition: Condition | None = None
    description: str | None = Field(default=None, max_length=2000)
    remarks: str | None = Field(default=None, max_length=2000)
    asking_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    purchase_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class ReserveIn(BaseModel):
    customer: CustomerRef
    until: date | None = None  # default: 7 days


class SellIn(BaseModel):
    customer: CustomerRef
    sold_price: Decimal = Price
    amount_received: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    balance_due_on: date | None = None  # default: 30 days


class WithdrawIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PhotoOut(BaseModel):
    id: UUID
    url: str
    width: int
    height: int


class StockOut(BaseModel):
    id: UUID
    kind: str
    brand: str
    model: str
    year: int | None
    hours: int | None
    hp: int | None
    registration_no: str | None
    condition: str
    description: str | None
    remarks: str | None
    asking_price: MoneyOut
    # owner only (None for other roles)
    purchase_price: MoneyOut | None
    acquired_on: date
    days_in_stock: int
    status: str
    reserved_customer_name: str | None
    reserved_customer_phone: str | None
    reserved_until: date | None
    sold_customer_name: str | None
    sold_price: MoneyOut | None
    sold_at: datetime | None
    withdrawn_reason: str | None
    due_id: UUID | None
    photos: list[PhotoOut]
    created_at: datetime
    match_count: int | None = None  # open leads that fit (available items only)


class AgeingBuckets(BaseModel):
    """Count of open stock items per ageing band."""

    fresh: int  # 0-30 days
    mid: int  # 31-60 days
    old: int  # 61-90 days
    critical: int  # 90+ days


class StockSummaryOut(BaseModel):
    available: int
    reserved: int
    stock_value: MoneyOut
    aged_90: int
    ageing: AgeingBuckets  # breakdown by ageing band
    sold_this_month: int
    sold_value_this_month: MoneyOut


# ---- stock <-> leads ----


class LinkOut(BaseModel):
    status: Literal["shared", "interested", "not_interested"]
    shared_at: datetime | None
    share_count: int
    view_count: int
    last_viewed_at: datetime | None
    revoked_at: datetime | None = None


class StockLeadMatchOut(BaseModel):
    lead_id: UUID
    customer_id: UUID
    customer_name: str
    phone: str
    stage: str
    score: str | None
    model_interest: str | None
    hp_wanted: int | None
    budget_max: MoneyOut | None
    match_score: int
    reasons: list[str]
    link: LinkOut | None
    opted_out: bool
    window_open: bool


class LeadStockMatchOut(BaseModel):
    stock_id: UUID
    kind: str
    brand: str
    model: str
    year: int | None
    hours: int | None
    hp: int | None
    asking_price: MoneyOut
    status: str
    cover_url: str | None
    match_score: int
    reasons: list[str]
    link: LinkOut | None


class ShareIn(BaseModel):
    lead_id: UUID
    client_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class ShareOut(BaseModel):
    channel: Literal["wa_session", "wa_template"]
    outbox_id: UUID
    link: LinkOut


class RevokeIn(BaseModel):
    lead_id: UUID


class InterestIn(BaseModel):
    lead_id: UUID
    status: Literal["interested", "not_interested"]


class BrowseItemOut(BaseModel):
    id: UUID
    kind: str
    brand: str
    model: str
    year: int | None
    hours: int | None
    hp: int | None
    condition: str
    description: str | None
    asking_price: MoneyOut
    cover_url: str | None
    dealer_name: str
    dealer_city: str | None
    dealer_phone: str | None


class BrowseOut(BaseModel):
    items: list[BrowseItemOut]
    total: int


class PriceChangeOut(BaseModel):
    old_price: MoneyOut
    new_price: MoneyOut
    changed_by: str | None
    at: datetime


class BulkImportRowError(BaseModel):
    row: int
    error: str


class BulkImportOut(BaseModel):
    created: int
    errors: list[BulkImportRowError]


class PublicListingOut(BaseModel):
    kind: str
    brand: str
    model: str
    year: int | None
    hours: int | None
    hp: int | None
    condition: str
    description: str | None
    asking_price: MoneyOut | None
    status: Literal["available", "reserved", "gone"]
    photos: list[str]
    dealer_name: str
    dealer_city: str | None
    dealer_phone: str | None
