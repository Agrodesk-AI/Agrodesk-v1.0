from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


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
