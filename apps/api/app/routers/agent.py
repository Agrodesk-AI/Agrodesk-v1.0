"""Mitra M4 dealer endpoints: the WhatsApp thread on a lead, "Why this reply?",
take over / hand back, the owner's on/off switch and the metrics card."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user, require_role
from app.deps.db import get_session_tenant
from app.services import lead_service, mitra_dealer_service

router = APIRouter(prefix="/v1", tags=["agent"])


class ConversationMessageOut(BaseModel):
    id: UUID
    direction: str
    sender: str  # customer | mitra | mitra_sequence | staff
    agent_run_id: UUID | None
    content: str | None
    media_url: str | None
    template_name: str | None
    status: str
    occurred_at: datetime


class ConversationOut(BaseModel):
    conversation_id: UUID | None
    summary: str | None
    needs_human: bool
    messages: list[ConversationMessageOut]


class RunDocumentOut(BaseModel):
    id: UUID
    title: str


class AgentRunOut(BaseModel):
    id: UUID
    status: str
    outcome: str | None
    created_at: datetime
    finished_at: datetime | None
    trigger_message_id: UUID | None
    intent: str | None
    intent_confidence: float | None
    language: str | None
    handoff_reason: str | None
    lead_changes: dict
    summarised: bool
    documents: list[RunDocumentOut]
    guard_trips: list
    model: str | None
    prompt_version: str | None
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: Decimal | None
    latency_ms: int | None
    error: str | None


class AgentSettingsOut(BaseModel):
    enabled: bool


class AgentSettingsIn(BaseModel):
    enabled: bool


class AgentMetricsOut(BaseModel):
    days: int
    runs: int
    by_status: dict[str, int]
    reply_seconds_p50: float | None
    reply_seconds_p90: float | None
    handoff_rate: float | None
    guard_trip_rate: float | None
    failed_rate: float | None
    handoff_reasons: dict[str, int]
    sequence_messages: dict[str, int]
    leads_waiting_for_human: int
    cost_usd: float


class TakeOverOut(BaseModel):
    needs_human: bool
    runs_skipped: int = 0
    messages_cancelled: int = 0
    tasks_closed: int = 0


def _dealer_id(principal: dict) -> UUID:
    if not principal["dealer_id"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "no_dealer_scope")
    return UUID(principal["dealer_id"])


async def _lead(session: AsyncSession, lead_id: UUID):
    lead = await lead_service.get(session, lead_id)
    if lead is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return lead


@router.get("/leads/{lead_id}/conversation", response_model=ConversationOut)
async def get_conversation(
    lead_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    return await mitra_dealer_service.conversation(session, await _lead(session, lead_id))


@router.get("/leads/{lead_id}/agent-runs", response_model=list[AgentRunOut])
async def list_agent_runs(
    lead_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[dict]:
    return await mitra_dealer_service.runs(session, await _lead(session, lead_id))


@router.post("/leads/{lead_id}/agent/take-over", response_model=TakeOverOut)
async def take_over(
    lead_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    lead = await _lead(session, lead_id)
    res = await mitra_dealer_service.take_over(session, lead, UUID(principal["user_id"]))
    return {"needs_human": True, **res}


@router.post("/leads/{lead_id}/agent/hand-back", response_model=TakeOverOut)
async def hand_back(
    lead_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    lead = await _lead(session, lead_id)
    res = await mitra_dealer_service.hand_back(session, lead, UUID(principal["user_id"]))
    return {"needs_human": False, **res}


@router.get("/dealer/agent", response_model=AgentSettingsOut)
async def get_agent_settings(
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    return {"enabled": await mitra_dealer_service.get_enabled(session, _dealer_id(principal))}


@router.put("/dealer/agent", response_model=AgentSettingsOut)
async def put_agent_settings(
    body: AgentSettingsIn,
    principal: dict = Depends(require_role("owner")),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    dealer_id = _dealer_id(principal)
    return {"enabled": await mitra_dealer_service.set_enabled(session, dealer_id, body.enabled)}


@router.get("/dealer/agent/metrics", response_model=AgentMetricsOut)
async def get_agent_metrics(
    days: int = Query(7, ge=1, le=90),
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    return await mitra_dealer_service.metrics(session, _dealer_id(principal), days)
