from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Author = Literal["customer", "mitra", "staff", "system"]
MediaKind = Literal["audio", "image", "video", "document", "sticker", "unknown"]


class LastMessage(BaseModel):
    author: Author
    text: str
    media_kind: MediaKind | None = None
    at: datetime


class RunBrief(BaseModel):
    outcome: str
    reason: str | None
    at: datetime


class RunOut(RunBrief):
    intent: str | None
    model: str | None
    prompt_version: str | None
    trace: list[str]
    tokens_in: int
    tokens_out: int
    cost_usd: float
    latency_ms: int


class ThreadSummaryOut(BaseModel):
    customer_id: UUID
    customer_name: str
    phone: str
    opted_out: bool
    lead_id: UUID | None
    lead_stage: str | None
    needs_human: bool
    owner_user_id: UUID | None
    owner_user_name: str | None = None  # name of the assigned staff member
    last_message: LastMessage | None
    last_run: RunBrief | None
    handoff_reason: str | None
    window_open: bool
    window_closes_at: datetime | None


class ThreadItemOut(BaseModel):
    id: UUID
    kind: Literal["message", "outbox"]
    author: Author
    staff_name: str | None = None
    text: str
    media_url: str | None = None
    transcript: str | None = None
    media_kind: MediaKind | None = None
    status: str
    error: str | None = None
    at: datetime
    run: RunOut | None = None


class ThreadOut(BaseModel):
    customer_id: UUID
    customer_name: str
    phone: str
    language: str
    opted_out: bool
    consent_whatsapp: bool = False
    lead_id: UUID | None
    lead_stage: str | None
    needs_human: bool
    agent_enabled: bool
    owner_user_id: UUID | None = None  # assigned staff member
    owner_user_name: str | None = None
    window_open: bool
    window_closes_at: datetime | None
    items: list[ThreadItemOut]


class InboxSummaryOut(BaseModel):
    needs_human: int


class ReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=1000)
    client_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class ReplyOut(BaseModel):
    outbox_id: UUID
    status: str


class TemplateReplyIn(BaseModel):
    """Send a template message to re-open a closed 24h window."""

    body: str = Field(min_length=1, max_length=200)
    client_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class AssignIn(BaseModel):
    """Assign a staff member to this chat thread."""

    user_id: UUID


class OwnershipOut(BaseModel):
    lead_id: UUID
    needs_human: bool
