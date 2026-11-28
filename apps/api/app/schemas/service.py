from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, PlainSerializer, model_validator

JobType = Literal["free_service", "paid_service", "warranty", "repair", "breakdown"]
JobStatus = Literal["open", "in_progress", "ready", "delivered", "cancelled"]
DueKind = Literal["tractor_balance", "service_bill", "parts", "implement", "other"]
PayMode = Literal["cash", "upi", "cheque", "bank", "other"]
Money = Decimal
# Always "1234.50" on the way out, whether the value was just written or reloaded.
MoneyOut = Annotated[Decimal, PlainSerializer(lambda v: f"{v:.2f}", return_type=str)]


class CustomerRef(BaseModel):
    """Either an existing customer, or name + phone (create-or-get by phone)."""

    customer_id: UUID | None = None
    name: str | None = Field(default=None, max_length=200)
    phone: str | None = None

    @model_validator(mode="after")
    def _one(self):
        if self.customer_id is None and not (self.name and self.phone):
            raise ValueError("customer_id or name + phone required")
        return self


# ---------------- service jobs ----------------


class JobCreateIn(BaseModel):
    customer: CustomerRef
    job_type: JobType
    tractor_model: str = Field(min_length=1, max_length=200)
    registration_no: str | None = Field(default=None, max_length=30)
    hour_meter: int | None = Field(default=None, ge=0, le=100000)
    complaint: str = Field(min_length=1, max_length=2000)
    assigned_user_id: UUID | None = None
    promised_at: datetime | None = None
    estimate_amount: Money | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class JobUpdateIn(BaseModel):
    assigned_user_id: UUID | None = None
    promised_at: datetime | None = None
    estimate_amount: Money | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    work_done: str | None = Field(default=None, max_length=4000)
    hour_meter: int | None = Field(default=None, ge=0, le=100000)
    discount_amount: Money | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class JobTransitionIn(BaseModel):
    to_status: JobStatus
    work_done: str | None = Field(default=None, max_length=4000)
    final_amount: Money | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    amount_paid: Money | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    next_service_due_on: date | None = None
    cancelled_reason: str | None = Field(default=None, max_length=500)
    hour_meter: int | None = Field(default=None, ge=0, le=100000)  # reading at delivery
    next_service_due_hours: int | None = Field(default=None, gt=0, le=100000)


class JobOut(BaseModel):
    id: UUID
    job_no: int
    job_type: str
    status: str
    customer_id: UUID
    customer_name: str
    customer_phone: str
    tractor_model: str
    registration_no: str | None
    hour_meter: int | None
    complaint: str
    work_done: str | None
    assigned_user_id: UUID | None
    assigned_name: str | None
    promised_at: datetime | None
    estimate_amount: MoneyOut | None
    final_amount: MoneyOut | None
    amount_paid: MoneyOut | None
    ready_at: datetime | None
    delivered_at: datetime | None
    cancelled_reason: str | None
    next_service_due_on: date | None
    next_service_due_hours: int | None = None
    discount_amount: MoneyOut = Decimal("0")
    due_id: UUID | None
    created_at: datetime
    lines: list["JobLineOut"] = []
    totals: "JobTotalsOut | None" = None


class JobLineIn(BaseModel):
    kind: Literal["part", "labour", "other"]
    description: str = Field(min_length=1, max_length=200)
    part_no: str | None = Field(default=None, max_length=50)
    qty: Decimal = Field(gt=0, le=9999, max_digits=10, decimal_places=2)
    unit_price: Money = Field(ge=0, max_digits=12, decimal_places=2)


class JobLineUpdateIn(BaseModel):
    kind: Literal["part", "labour", "other"] | None = None
    description: str | None = Field(default=None, min_length=1, max_length=200)
    part_no: str | None = Field(default=None, max_length=50)
    qty: Decimal | None = Field(default=None, gt=0, le=9999, max_digits=10, decimal_places=2)
    unit_price: Money | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class JobLineOut(BaseModel):
    id: UUID
    kind: str
    description: str
    part_no: str | None
    qty: Decimal
    unit_price: MoneyOut
    amount: MoneyOut


class JobTotalsOut(BaseModel):
    parts: MoneyOut
    labour: MoneyOut
    other: MoneyOut
    subtotal: MoneyOut
    discount: MoneyOut
    total: MoneyOut


class PartSuggestOut(BaseModel):
    kind: str
    description: str
    part_no: str | None
    unit_price: MoneyOut
    uses: int


class JobCardOut(BaseModel):
    dealer_name: str
    dealer_city: str | None
    dealer_phone: str | None
    job: "JobOut"
    printed_at: datetime


class JobShareIn(BaseModel):
    client_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class JobShareOut(BaseModel):
    channel: Literal["wa_session", "wa_template"]
    outbox_id: UUID


# ---------------- dues ----------------


class DueCreateIn(BaseModel):
    customer: CustomerRef
    kind: DueKind
    amount: Money = Field(gt=0, max_digits=12, decimal_places=2)
    due_on: date
    description: str | None = Field(default=None, max_length=500)
    assigned_user_id: UUID | None = None


class DueUpdateIn(BaseModel):
    assigned_user_id: UUID | None = None
    due_on: date | None = None
    promised_on: date | None = None
    description: str | None = Field(default=None, max_length=500)


class PaymentIn(BaseModel):
    amount: Money = Field(gt=0, max_digits=12, decimal_places=2)
    mode: PayMode
    reference: str | None = Field(default=None, max_length=100)
    received_on: date | None = None  # defaults to today (IST)


class WriteOffIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PaymentOut(BaseModel):
    id: UUID
    amount: MoneyOut
    mode: str
    reference: str | None
    received_on: date
    recorded_by_name: str | None
    created_at: datetime


class DueOut(BaseModel):
    id: UUID
    customer_id: UUID
    customer_name: str
    customer_phone: str
    service_job_id: UUID | None
    kind: str
    description: str | None
    amount: MoneyOut
    balance: MoneyOut
    due_on: date
    days_overdue: int
    bucket: str
    status: str
    assigned_user_id: UUID | None
    assigned_name: str | None
    promised_on: date | None
    disputed: bool
    last_contact_at: datetime | None
    closed_at: datetime | None
    write_off_reason: str | None
    created_at: datetime


class DueDetailOut(DueOut):
    payments: list[PaymentOut]


class AgeingBucket(BaseModel):
    bucket: str
    count: int
    balance: MoneyOut


class DuesSummaryOut(BaseModel):
    open_count: int
    outstanding: MoneyOut
    overdue: MoneyOut
    promised_this_week: MoneyOut
    collected_this_month: MoneyOut
    buckets: list[AgeingBucket]


JobOut.model_rebuild()
JobCardOut.model_rebuild()
