from datetime import date, datetime
from uuid import UUID

from sqlalchemy import TIMESTAMP, Boolean, Date, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class SubsidyScheme(UUIDPKMixin, TimestampMixin, Base):
    """A government subsidy or assistance scheme relevant to farmers.
    `scope` is 'central' or the state code (e.g. 'MH').
    `criteria` is a JSONB dict the rules engine evaluates against farmer profile."""

    __tablename__ = "subsidy_schemes"

    name: Mapped[str] = mapped_column(String(300), nullable=False)
    name_local: Mapped[str | None] = mapped_column(String(300))
    scope: Mapped[str] = mapped_column(String(10), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    criteria: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    benefit_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500))
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    state_id: Mapped[int | None] = mapped_column(ForeignKey("states.id"))
