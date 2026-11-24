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


class StockSummaryOut(BaseModel):
    available: int
    reserved: int
    stock_value: MoneyOut
    aged_90: int
    sold_this_month: int
    sold_value_this_month: MoneyOut
