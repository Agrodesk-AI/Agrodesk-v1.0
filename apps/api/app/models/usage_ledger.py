from datetime import date
from typing import Literal
from uuid import UUID

from sqlalchemy import BigInteger, Date, Enum, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

UsageType = Literal["agent_tokens", "wa_messages", "kb_storage"]
USAGE_TYPES: tuple[UsageType, ...] = ("agent_tokens", "wa_messages", "kb_storage")


class UsageLedger(Base):
    __tablename__ = "usage_ledger"

    dealer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("dealers.id", ondelete="CASCADE"), primary_key=True
    )
    month: Mapped[date] = mapped_column(Date, primary_key=True)
    type: Mapped[UsageType] = mapped_column(
        Enum(*USAGE_TYPES, name="usage_ledger_type", native_enum=False, create_constraint=True),
        primary_key=True,
    )
    quantity: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=text("0"))
    limit_soft: Mapped[int | None] = mapped_column(BigInteger)
    limit_hard: Mapped[int | None] = mapped_column(BigInteger)
