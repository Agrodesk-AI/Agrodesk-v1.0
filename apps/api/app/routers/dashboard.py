"""Owner dashboard + daily brief settings."""

from datetime import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import require_role
from app.deps.db import get_session_platform, get_session_tenant
from app.models import Dealer, User
from app.schemas.dashboard import (
    BriefPreviewOut,
    BriefSettingsIn,
    BriefSettingsOut,
    DashboardOut,
)
from app.services import brief_service, dashboard_service

router = APIRouter(prefix="/v1/dealer", tags=["dealer"])
owner_only = require_role("owner")


async def _dealer(session: AsyncSession, principal: dict) -> Dealer:
    dealer = await session.get(Dealer, UUID(principal["dealer_id"]))
    if dealer is None:
        raise HTTPException(404, "not_found")
    return dealer


def _settings_out(d: Dealer) -> BriefSettingsOut:
    return BriefSettingsOut(
        enabled=d.brief_enabled, time=d.brief_time.strftime("%H:%M"), language=d.default_language
    )


@router.get("/dashboard", response_model=DashboardOut)
async def dashboard(
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> DashboardOut:
    return await dashboard_service.build(session, UUID(principal["dealer_id"]))


@router.get("/brief-settings", response_model=BriefSettingsOut)
async def get_brief_settings(
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> BriefSettingsOut:
    return _settings_out(await _dealer(session, principal))


@router.put("/brief-settings", response_model=BriefSettingsOut)
async def put_brief_settings(
    body: BriefSettingsIn,
    principal: dict = Depends(owner_only),
    # dealers is admin-write under RLS (so nobody self-verifies); this route touches only
    # the brief fields of the caller's own dealer row.
    session: AsyncSession = Depends(get_session_platform),
) -> BriefSettingsOut:
    dealer = await _dealer(session, principal)
    dealer.brief_enabled = body.enabled
    dealer.brief_time = time.fromisoformat(body.time)
    await session.flush()
    return _settings_out(dealer)


@router.get("/brief/preview", response_model=BriefPreviewOut)
async def brief_preview(
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> BriefPreviewOut:
    dealer = await _dealer(session, principal)
    me = await session.get(User, UUID(principal["user_id"]))
    return BriefPreviewOut(**await brief_service.preview(session, dealer, me.name if me else ""))
