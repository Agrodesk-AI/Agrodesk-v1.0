from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import TIMESTAMP, Boolean, Date, Integer, String, Text, Time, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class Dealer(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "dealers"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    brands: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=list)
    city: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    default_language: Mapped[str] = mapped_column(String(10), nullable=False, default="mr")
    whatsapp_number: Mapped[str | None] = mapped_column(String(20))
    business_hours: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    # Only verified dealers receive farmer leads (design §5 trade-off 10).
    verified_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    verified_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    routing_daily_cap: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    # Owner's daily WhatsApp brief (local IST time; design v1 §3.5).
    brief_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    brief_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(8, 30))
    agent_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    token_budget_monthly: Mapped[int | None] = mapped_column(Integer)
    tokens_used_this_month: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    token_usage_month: Mapped[date | None] = mapped_column(Date)
    # Onboarding + billing (design §3, §6)
    business_type: Mapped[str | None] = mapped_column(String(30), default="authorized")
    gst_number: Mapped[str | None] = mapped_column(String(15))
    address: Mapped[str | None] = mapped_column(Text)
    onboarding_status: Mapped[str] = mapped_column(String(20), default="active")
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    setup_checklist: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    # WhatsApp BSP — Gupshup (design §7)
    wa_provider: Mapped[str] = mapped_column(String(20), default="agrodesk")
    gupshup_app_id: Mapped[str | None] = mapped_column(String(100))
    gupshup_api_key: Mapped[str | None] = mapped_column(Text)
    waba_id: Mapped[str | None] = mapped_column(String(100))
    waba_phone_number_id: Mapped[str | None] = mapped_column(String(100))
