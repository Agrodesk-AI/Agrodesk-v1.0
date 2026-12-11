from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, PlainSerializer

MoneyOut = Annotated[Decimal, PlainSerializer(lambda v: f"{v:.2f}", return_type=str)]
QtyOut = Annotated[Decimal, PlainSerializer(lambda v: f"{v:.2f}", return_type=str)]


class PartCreateIn(BaseModel):
    part_no: str = Field(min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=200)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    cost_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    qty_on_hand: Decimal = Field(default=Decimal("0"), ge=0, max_digits=10, decimal_places=2)
    min_qty: Decimal = Field(default=Decimal("0"), ge=0, max_digits=10, decimal_places=2)


class PartUpdateIn(BaseModel):
    part_no: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, min_length=1, max_length=200)
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    cost_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    min_qty: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class RestockIn(BaseModel):
    qty: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class PartOut(BaseModel):
    id: UUID
    part_no: str
    description: str
    unit_price: MoneyOut
    cost_price: MoneyOut | None
    qty_on_hand: QtyOut
    min_qty: QtyOut
    low_stock: bool
    created_at: datetime
    updated_at: datetime


class PartListOut(BaseModel):
    items: list[PartOut]
    total: int
    low_stock_count: int
