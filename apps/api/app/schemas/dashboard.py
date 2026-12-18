from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.usage import LedgerMetricOut


class Totals(BaseModel):
    open_leads: int
    hot_open: int
    new_today: int
    won_today: int
    won_mtd: int
    lost_mtd: int
    overdue: int


class StageCount(BaseModel):
    stage: str
    count: int


class SourceCount(BaseModel):
    source: str
    count: int


class OverdueLeadOut(BaseModel):
    lead_id: UUID
    customer_name: str
    model_interest: str | None
    owner_name: str | None
    score: str | None
    next_action_at: datetime


class GuideStats(BaseModel):
    pending: int
    due_soon: int
    received_30d: int
    responded_30d: int
    rerouted_away_30d: int
    response_rate_30d: float | None


class GuideLeadOut(BaseModel):
    lead_id: UUID
    customer_name: str
    model_interest: str | None
    sla_due_at: datetime


class StaffRow(BaseModel):
    user_id: UUID
    name: str
    role: str
    open_leads: int
    overdue: int
    due_today: int
    done_today: int


class AttentionOut(BaseModel):
    handoffs: int  # WhatsApp chats Riva handed to staff
    aged_stock: int  # used stock 90+ days
    stock_opens_24h: int  # stock share links opened in the last 24 h
    jobs_ready: int  # workshop jobs ready for pickup
    dues_overdue: int
    dues_overdue_amount: Decimal


class DashboardOut(BaseModel):
    dealer_name: str
    day: date
    generated_at: datetime
    totals: Totals
    pipeline: list[StageCount]
    sources_mtd: list[SourceCount]
    overdue_leads: list[OverdueLeadOut]
    guide: GuideStats
    guide_leads: list[GuideLeadOut]
    staff: list[StaffRow]
    attention: AttentionOut | None = None
    usage: dict[str, LedgerMetricOut] = Field(default_factory=dict)


class FunnelStage(BaseModel):
    stage: str
    count: int


class ConversionFunnelOut(BaseModel):
    period_days: int | None  # None = all time
    total: int
    stages: list[FunnelStage]
    won: int
    lost: int
    win_rate: float | None  # won / (won + lost), None if no closed leads
    avg_days_to_close: float | None  # avg days from creation to won_at


class SourceBreakdownOut(BaseModel):
    period_days: int | None  # None = all time
    sources: list[SourceCount]
    total: int
    top_source: str | None  # source with highest count, None if no leads


class BriefSettingsOut(BaseModel):
    enabled: bool
    time: str  # "HH:MM", IST
    language: str


class BriefSettingsIn(BaseModel):
    enabled: bool
    time: str = Field(pattern=r"^\d{2}:\d{2}$")

    @field_validator("time")
    @classmethod
    def _valid_time(cls, v: str) -> str:
        t = time.fromisoformat(v)
        if not time(5, 0) <= t <= time(11, 0):
            raise ValueError("brief time must be between 05:00 and 11:00 IST")
        if t.minute % 15:
            raise ValueError("brief time must be on a 15-minute step")
        return v


class BriefPreviewOut(BaseModel):
    template_name: str
    language: str
    template_vars: dict[str, str]
    text: str


# ---- dealer profile (settings) ----
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class DealerProfileOut(BaseModel):
    id: UUID
    name: str
    brands: list[str]
    city: str | None
    district: str | None
    state: str | None
    default_language: str
    whatsapp_number: str | None
    business_hours: dict[str, list[str] | None]
    verified: bool
    status: str


class DealerProfileIn(BaseModel):
    brands: list[str] = Field(default_factory=list, max_length=20)
    city: str | None = Field(default=None, max_length=100)
    default_language: str = Field(pattern=r"^(en|hi|mr|gu|pa|bn|ta|te|kn|ml|or|as|ur)$")
    whatsapp_number: str | None = None
    business_hours: dict[str, list[str] | None]

    @field_validator("brands")
    @classmethod
    def _brands(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for b in v:
            b = b.strip()
            if b and b.lower() not in {x.lower() for x in out}:
                out.append(b[:100])
        return out

    @field_validator("business_hours")
    @classmethod
    def _hours(cls, v: dict) -> dict:
        if set(v) - set(DAYS):
            raise ValueError("unknown day")
        out: dict[str, list[str] | None] = {}
        for d in DAYS:
            span = v.get(d)
            if not span:
                out[d] = None
                continue
            if len(span) != 2:
                raise ValueError(f"{d}: need [open, close]")
            start, end = time.fromisoformat(span[0]), time.fromisoformat(span[1])
            if end <= start:
                raise ValueError(f"{d}: close must be after open")
            out[d] = [start.strftime("%H:%M"), end.strftime("%H:%M")]
        if all(x is None for x in out.values()):
            raise ValueError("open at least one day")
        return out
