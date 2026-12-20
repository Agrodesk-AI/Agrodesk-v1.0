from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Category = Literal["complaint", "service_request", "parts_inquiry", "general", "callback"]
Status = Literal["open", "in_progress", "waiting_customer", "resolved", "closed"]
Priority = Literal["low", "normal", "high", "urgent"]
Language = Literal["en", "hi", "mr"]
ActorType = Literal["customer", "staff", "system"]
ClientKey = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class SupportDealerOut(BaseModel):
    dealer_id: UUID
    dealer_name: str
    customer_id: UUID
    language: str
    city: str | None = None
    state: str | None = None


class SupportCaseCreateIn(BaseModel):
    customer_id: UUID
    category: Category | None = None
    subject: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    service_job_id: UUID | None = None
    part_query: str | None = Field(default=None, max_length=200)
    language: Language = "en"
    client_key: str | None = Field(
        default=None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"
    )


class SupportCaseAckOut(BaseModel):
    case_id: UUID
    case_no: int
    category: str
    priority: str
    status: str
    acknowledged: bool = True
    message: str
    created_at: datetime


class SupportCaseEventOut(BaseModel):
    id: UUID
    type: str
    body: str | None
    payload: dict | None
    actor_type: ActorType
    actor_id: UUID | None
    created_at: datetime


class SupportCaseOut(BaseModel):
    id: UUID
    case_no: int
    dealer_id: UUID
    dealer_name: str | None = None
    customer_id: UUID
    category: str
    status: str
    priority: str
    subject: str
    description: str
    language: str
    service_job_id: UUID | None
    part_query: str | None
    needs_human: bool
    assigned_user_id: UUID | None = None
    assigned_name: str | None = None
    acknowledged_at: datetime
    first_response_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    events: list[SupportCaseEventOut] = []


class SupportCaseSummaryOut(BaseModel):
    id: UUID
    case_no: int
    customer_id: UUID
    customer_name: str
    customer_phone: str
    category: str
    status: str
    priority: str
    subject: str
    language: str
    service_job_id: UUID | None
    needs_human: bool
    assigned_user_id: UUID | None
    assigned_name: str | None = None
    last_event_type: str | None = None
    last_event_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class SupportCaseDetailOut(SupportCaseOut):
    customer_name: str
    customer_phone: str
    customer_language: str
    opted_out: bool
    service_job: "ServiceJobStatusOut | None" = None


class SupportMessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class SupportReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    client_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class SupportAssignIn(BaseModel):
    user_id: UUID


class SupportStatusIn(BaseModel):
    status: Status


class SupportSummaryOut(BaseModel):
    open: int
    unassigned: int
    urgent: int
    needs_human: int


class ServiceJobStatusOut(BaseModel):
    id: UUID
    job_no: int
    job_type: str
    status: str
    tractor_model: str
    registration_no: str | None
    complaint: str
    work_done: str | None
    promised_at: datetime | None
    ready_at: datetime | None
    created_at: datetime


class PartAvailabilityOut(BaseModel):
    part_no: str
    description: str
    availability: Literal["in_stock", "low_stock", "out_of_stock"]
    in_stock: bool


SupportCaseDetailOut.model_rebuild()
