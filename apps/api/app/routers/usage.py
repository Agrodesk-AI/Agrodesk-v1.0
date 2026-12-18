"""Dealer usage tracking — current counters, limits, feature gates."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.db import get_session_tenant
from app.schemas.usage import UsageSummaryOut
from app.services import usage_ledger, usage_service

router = APIRouter(prefix="/v1/dealer/usage", tags=["usage"])


@router.get("", response_model=UsageSummaryOut)
async def get_usage(
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Current month usage summary for authenticated dealer."""
    if not principal["dealer_id"]:
        raise HTTPException(status_code=403, detail="dealer_required")
    dealer_id = UUID(principal["dealer_id"])
    summary = await usage_service.get_usage_summary(session, dealer_id)
    return UsageSummaryOut(
        **summary, ledger=await usage_ledger.get_usage_summary(session, dealer_id)
    )


@router.get("/check/{feature}")
async def check_feature(
    feature: str,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Check if specific feature is enabled for dealer's plan."""
    enabled = await usage_service.check_feature(session, principal["dealer_id"], feature)
    return {"feature": feature, "enabled": enabled}
