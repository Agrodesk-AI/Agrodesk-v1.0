"""Owner dashboard + daily brief settings."""

from datetime import time
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.business_hours import DEFAULT as DEFAULT_HOURS
from app.deps.auth import require_role
from app.deps.db import get_session_platform, get_session_tenant
from app.models import Dealer, User
from app.schemas.dashboard import (
    BriefPreviewOut,
    BriefSettingsIn,
    BriefSettingsOut,
    ConversionFunnelOut,
    DashboardOut,
    DealerProfileIn,
    DealerProfileOut,
    SourceBreakdownOut,
)
from app.schemas.munshi import MunshiAnswerOut, MunshiAskIn
from app.security.phone import normalize_phone
from app.services import (
    audit_service,
    brief_service,
    dashboard_service,
    munshi_service,
    usage_ledger,
)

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
    dealer_id = UUID(principal["dealer_id"])
    dashboard = await dashboard_service.build(session, dealer_id)
    dashboard.usage = await usage_ledger.get_usage_summary(session, dealer_id)
    return dashboard


@router.post("/munshi/ask", response_model=MunshiAnswerOut)
async def ask_munshi(
    body: MunshiAskIn,
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> MunshiAnswerOut:
    return await munshi_service.ask(session, UUID(principal["dealer_id"]), body.question)


@router.get("/analytics/funnel", response_model=ConversionFunnelOut)
async def conversion_funnel(
    period: Literal["7", "30", "90", "all"] = "30",
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> ConversionFunnelOut:
    """Lead conversion funnel with counts per stage and win rate."""
    days = None if period == "all" else int(period)
    return await dashboard_service.conversion_funnel(
        session, UUID(principal["dealer_id"]), period_days=days
    )


@router.get("/analytics/sources", response_model=SourceBreakdownOut)
async def source_breakdown(
    period: Literal["7", "30", "90", "all"] = "30",
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> SourceBreakdownOut:
    """Lead counts per source with period filter."""
    days = None if period == "all" else int(period)
    return await dashboard_service.source_breakdown(
        session, UUID(principal["dealer_id"]), period_days=days
    )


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
    before = {"enabled": dealer.brief_enabled, "time": dealer.brief_time}
    dealer.brief_enabled = body.enabled
    dealer.brief_time = time.fromisoformat(body.time)
    await session.flush()
    changes = audit_service.diff(
        before, {"enabled": dealer.brief_enabled, "time": dealer.brief_time}
    )
    if changes:
        await audit_service.record(
            session,
            principal=principal,
            action="dealer.brief_settings",
            entity_type="dealer",
            entity_id=dealer.id,
            entity_label=dealer.name,
            changes=changes,
        )
    return _settings_out(dealer)


@router.get("/brief/preview", response_model=BriefPreviewOut)
async def brief_preview(
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> BriefPreviewOut:
    dealer = await _dealer(session, principal)
    me = await session.get(User, UUID(principal["user_id"]))
    return BriefPreviewOut(**await brief_service.preview(session, dealer, me.name if me else ""))


# ---------------- dealer profile (settings) ----------------


def _profile_out(d: Dealer) -> DealerProfileOut:
    return DealerProfileOut(
        id=d.id,
        name=d.name,
        brands=d.brands or [],
        city=d.city,
        district=d.district,
        state=d.state,
        default_language=d.default_language,
        whatsapp_number=d.whatsapp_number,
        business_hours=d.business_hours or DEFAULT_HOURS,
        verified=d.verified_at is not None,
        status=d.status,
    )


@router.get("/profile", response_model=DealerProfileOut)
async def get_profile(
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> DealerProfileOut:
    return _profile_out(await _dealer(session, principal))


@router.put("/profile", response_model=DealerProfileOut)
async def put_profile(
    body: DealerProfileIn,
    principal: dict = Depends(owner_only),
    # admin-write table (see put_brief_settings); only these fields, own dealer only.
    # Name, verification, status and routing cap stay with platform admins.
    session: AsyncSession = Depends(get_session_platform),
) -> DealerProfileOut:
    dealer = await _dealer(session, principal)
    try:
        wa = normalize_phone(body.whatsapp_number) if body.whatsapp_number else None
    except ValueError:
        raise HTTPException(422, "bad_phone") from None
    fields = ("brands", "city", "default_language", "whatsapp_number", "business_hours")
    before = {f: getattr(dealer, f) for f in fields}
    dealer.brands = body.brands
    dealer.city = body.city
    dealer.default_language = body.default_language
    dealer.whatsapp_number = wa
    dealer.business_hours = body.business_hours
    await session.flush()
    changes = audit_service.diff(before, {f: getattr(dealer, f) for f in fields})
    if changes:
        await audit_service.record(
            session,
            principal=principal,
            action="dealer.profile",
            entity_type="dealer",
            entity_id=dealer.id,
            entity_label=dealer.name,
            changes=changes,
        )
    return _profile_out(dealer)
