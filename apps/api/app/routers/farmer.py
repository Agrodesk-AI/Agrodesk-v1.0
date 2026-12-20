from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_farmer, get_principal, require_role
from app.deps.db import get_session_platform, get_session_tenant
from app.models import Account, Farmer
from app.routers.auth import account_for_principal, tokens_for_account
from app.schemas.auth import TokenPair
from app.schemas.catalogue import SharedTractorOut
from app.schemas.farmer import FarmerOnboardIn, FarmerOut, FarmerUpdateIn
from app.schemas.farmer_appeal import (
    AdminAppealOut,
    AppealDecisionIn,
    AppealIn,
    AppealOut,
    AppealReceipt,
)
from app.schemas.farmer_chat import FarmerChatIn, FarmerChatOut
from app.schemas.subsidy import SchemeMatchOut, SubsidyGuidanceOut
from app.services import (
    catalogue_service,
    farmer_appeal_service,
    farmer_chat,
    farmer_service,
    subsidy_service,
)

router = APIRouter(prefix="/v1/farmer", tags=["farmer"])
admin_router = APIRouter(prefix="/v1/admin/farmers", tags=["admin"])


def _raise(e: farmer_service.FarmerError):
    raise HTTPException(e.status, e.code) from None


@router.post("/onboard", response_model=TokenPair, status_code=201)
async def onboard(
    body: FarmerOnboardIn,
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
) -> TokenPair:
    """Any phone-verified account (new, or a dealer staff who also farms) can add a
    farmer profile once. Returns tokens already switched to the farmer profile."""
    account = await account_for_principal(session, principal)
    if account is None:
        raise HTTPException(401, "no_such_account")
    try:
        farmer = await farmer_service.onboard(session, account.id, body)
    except farmer_service.FarmerError as e:
        _raise(e)
    return await tokens_for_account(session, account, str(farmer.id))


async def _me(session: AsyncSession, principal: dict) -> tuple[Farmer, Account]:
    # RLS limits both reads to the caller's own rows.
    farmer = await session.scalar(select(Farmer).where(Farmer.id == principal["farmer_id"]))
    account = await session.get(Account, principal["account_id"]) if farmer else None
    if farmer is None or account is None:
        raise HTTPException(404, "not_found")
    return farmer, account


@router.get("/me", response_model=FarmerOut)
async def get_me(
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> FarmerOut:
    farmer, account = await _me(session, principal)
    return await farmer_service.to_out(session, farmer, account.phone, farmer.language)


@router.patch("/me", response_model=FarmerOut)
async def patch_me(
    body: FarmerUpdateIn,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> FarmerOut:
    farmer, account = await _me(session, principal)
    try:
        await farmer_service.update(session, farmer, body)
    except farmer_service.FarmerError as e:
        _raise(e)
    return await farmer_service.to_out(session, farmer, account.phone, farmer.language)


@router.get("/catalogue", response_model=list[SharedTractorOut])
async def catalogue(
    _: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[SharedTractorOut]:
    return await catalogue_service.list_shared_models(session)


@router.post("/chat", response_model=FarmerChatOut)
async def chat(
    body: FarmerChatIn,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> FarmerChatOut:
    farmer, _account = await _me(session, principal)
    if farmer.status == "suspended":
        raise HTTPException(403, "farmer_suspended")
    return await farmer_chat.answer(session, farmer, body)


@router.get("/subsidies", response_model=SubsidyGuidanceOut)
async def subsidy_guidance(
    land_ha: float | None = None,
    category: str | None = None,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> SubsidyGuidanceOut:
    """Check which subsidy schemes the farmer may be eligible for.
    Returns guidance only — not an official approval."""
    farmer, _account = await _me(session, principal)
    result = await subsidy_service.check_eligibility(
        session,
        farmer,
        land_ha=land_ha,
        category=category,
    )
    return SubsidyGuidanceOut(
        matches=[SchemeMatchOut.model_validate(m, from_attributes=True) for m in result.matches],
        disclaimer=result.disclaimer,
        farmer_state=result.farmer_state,
        checked_at=result.checked_at,
    )


class StatusChangeIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


@admin_router.post("/{farmer_id}/warn")
async def warn_farmer(
    farmer_id: UUID,
    body: StatusChangeIn,
    _: dict = Depends(require_role("platform_admin")),
    s: AsyncSession = Depends(get_session_platform),
) -> dict:
    f = await s.get(Farmer, farmer_id)
    if f is None:
        raise HTTPException(404, "not_found")
    if f.status == "suspended":
        raise HTTPException(409, "already_suspended")
    f.status = "warned"
    await s.flush()
    return {"id": str(f.id), "status": f.status, "reason": body.reason}


@admin_router.post("/{farmer_id}/suspend")
async def suspend_farmer(
    farmer_id: UUID,
    body: StatusChangeIn,
    _: dict = Depends(require_role("platform_admin")),
    s: AsyncSession = Depends(get_session_platform),
) -> dict:
    f = await s.get(Farmer, farmer_id)
    if f is None:
        raise HTTPException(404, "not_found")
    f.status = "suspended"
    await s.flush()
    return {"id": str(f.id), "status": f.status, "reason": body.reason}


@admin_router.post("/{farmer_id}/reinstate")
async def reinstate_farmer(
    farmer_id: UUID,
    _: dict = Depends(require_role("platform_admin")),
    s: AsyncSession = Depends(get_session_platform),
) -> dict:
    f = await s.get(Farmer, farmer_id)
    if f is None:
        raise HTTPException(404, "not_found")
    f.status = "active"
    await s.flush()
    return {"id": str(f.id), "status": f.status}


@router.get("/appeal", response_model=AppealOut | None)
async def latest_appeal(
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> AppealOut | None:
    row = await farmer_appeal_service.latest(session, UUID(principal["farmer_id"]))
    return AppealOut.model_validate(row) if row is not None else None


@router.post("/appeal", response_model=AppealReceipt)
async def appeal(
    body: AppealIn,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_tenant),
) -> AppealReceipt:
    farmer = await farmer_appeal_service.submit(session, UUID(principal["farmer_id"]), body.reason)
    return AppealReceipt(status=farmer.status)


@admin_router.get("/appeals", response_model=list[AdminAppealOut])
async def appeal_queue(
    status: Literal["pending", "reviewed"] = "pending",
    _: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
) -> list[AdminAppealOut]:
    return [
        AdminAppealOut(**AppealOut.model_validate(row).model_dump(), farmer_name=name)
        for row, name in await farmer_appeal_service.queue(session, reviewed=status == "reviewed")
    ]


@admin_router.post("/appeals/{appeal_id}/decide", response_model=AdminAppealOut)
async def decide_appeal(
    appeal_id: UUID,
    body: AppealDecisionIn,
    principal: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
) -> AdminAppealOut:
    row, name = await farmer_appeal_service.decide(
        session, appeal_id, UUID(principal["user_id"]), body
    )
    return AdminAppealOut(**AppealOut.model_validate(row).model_dump(), farmer_name=name)
