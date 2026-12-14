from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class DealerAgentConfig(UUIDPKMixin, TimestampMixin, Base):
    """Per-dealer per-agent persona, guardrails, and voice settings."""

    __tablename__ = "dealer_agent_config"
    __table_args__ = (
        UniqueConstraint("dealer_id", "agent_type", name="uq_dealer_agent_type"),
    )

    dealer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("dealers.id", ondelete="CASCADE"), nullable=False
    )
    agent_type: Mapped[str] = mapped_column(String(30), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Persona
    display_name: Mapped[str | None] = mapped_column(String(100))
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    tagline: Mapped[str | None] = mapped_column(String(200))
    greeting_template: Mapped[str | None] = mapped_column(Text)
    language_preference: Mapped[str] = mapped_column(String(10), default="hi")
    tone: Mapped[str] = mapped_column(String(30), default="professional")

    # Guardrails — KB visibility
    hidden_kb_doc_ids: Mapped[list] = mapped_column(JSONB, default=list)
    internal_only_doc_ids: Mapped[list] = mapped_column(JSONB, default=list)
    price_visibility: Mapped[str] = mapped_column(String(20), default="show")
    stock_visibility: Mapped[str] = mapped_column(String(20), default="all")
    competitor_policy: Mapped[str] = mapped_column(String(20), default="redirect")

    # Guardrails — behavior
    blocked_topics: Mapped[list] = mapped_column(JSONB, default=list)
    sensitive_topics: Mapped[list] = mapped_column(JSONB, default=list)
    handoff_keywords: Mapped[list] = mapped_column(JSONB, default=list)
    max_turns_before_handoff: Mapped[int] = mapped_column(Integer, default=10)
    negotiation_style: Mapped[str] = mapped_column(String(20), default="redirect")
    followup_level: Mapped[str] = mapped_column(String(10), default="moderate")
    auto_discount_policy: Mapped[str] = mapped_column(String(20), default="never")
    discount_range_pct: Mapped[int] = mapped_column(SmallInteger, default=0)

    # Voice (Pipecat + Sarvam)
    voice_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    voice_language: Mapped[str] = mapped_column(String(10), default="hi")
    tts_voice_id: Mapped[str | None] = mapped_column(String(100))
    call_disclaimer_text: Mapped[str | None] = mapped_column(Text)
    max_call_duration_sec: Mapped[int] = mapped_column(Integer, default=300)

    # Auto-assign
    auto_assign_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_assign_schedule: Mapped[dict | None] = mapped_column(JSONB)
    max_auto_calls_per_day: Mapped[int] = mapped_column(Integer, default=20)
    cool_off_hours: Mapped[int] = mapped_column(Integer, default=24)


class PlatformGuardrail(UUIDPKMixin, TimestampMixin, Base):
    """Agrodesk-managed guardrails applied to all agents (non-overridable by dealers)."""

    __tablename__ = "platform_guardrails"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    rule_type: Mapped[str] = mapped_column(String(20), nullable=False)
    rule_config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AgentFeedback(UUIDPKMixin, Base):
    """Dealer rates or edits an agent response (feeds RL pipeline)."""

    __tablename__ = "agent_feedback"

    dealer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("dealers.id", ondelete="CASCADE"), nullable=False
    )
    agent_type: Mapped[str] = mapped_column(String(30), nullable=False)
    conversation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    message_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    rating: Mapped[int | None] = mapped_column(SmallInteger)
    dealer_edit: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default="now()", nullable=False
    )


class DealerAgentExample(UUIDPKMixin, Base):
    """Curated few-shot examples per dealer for prompt injection."""

    __tablename__ = "dealer_agent_examples"

    dealer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("dealers.id", ondelete="CASCADE"), nullable=False
    )
    agent_type: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_message: Mapped[str] = mapped_column(Text, nullable=False)
    ideal_response: Mapped[str] = mapped_column(Text, nullable=False)
    context_tags: Mapped[list] = mapped_column(JSONB, default=list)
    source: Mapped[str] = mapped_column(String(20), default="manual")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default="now()", nullable=False
    )


class AgentPromptVersion(UUIDPKMixin, Base):
    """Versioned system prompts per agent type for A/B testing."""

    __tablename__ = "agent_prompt_versions"
    __table_args__ = (
        UniqueConstraint("agent_type", "version", name="uq_agent_prompt_version"),
    )

    agent_type: Mapped[str] = mapped_column(String(30), nullable=False)
    version: Mapped[str] = mapped_column(String(10), nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    change_notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    is_candidate: Mapped[bool] = mapped_column(Boolean, default=False)
    traffic_pct: Mapped[int] = mapped_column(SmallInteger, default=0)
    positive_rate: Mapped[float | None] = mapped_column(Float)
    total_conversations: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default="now()", nullable=False
    )
