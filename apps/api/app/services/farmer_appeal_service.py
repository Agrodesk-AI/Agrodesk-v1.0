from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Farmer, FarmerAppeal
from app.schemas.farmer_appeal import AppealDecisionIn


async def latest(session: AsyncSession, farmer_id: UUID) -> FarmerAppeal | None:
    return await session.scalar(
        select(FarmerAppeal)
        .where(FarmerAppeal.farmer_id == farmer_id)
        .order_by(FarmerAppeal.created_at.desc(), FarmerAppeal.id.desc())
        .limit(1)
    )


async def submit(session: AsyncSession, farmer_id: UUID, reason: str) -> Farmer:
    farmer = await session.get(Farmer, farmer_id, with_for_update=True)
    if farmer is None:
        raise HTTPException(404, "not_found")
    if farmer.status not in {"warned", "suspended"}:
        raise HTTPException(409, "not_actionable")
    pending = await session.scalar(
        select(FarmerAppeal).where(
            FarmerAppeal.farmer_id == farmer_id, FarmerAppeal.decision.is_(None)
        )
    )
    if pending is None:
        session.add(FarmerAppeal(farmer_id=farmer_id, reason=reason, farmer_status=farmer.status))
        await session.flush()
    return farmer


async def queue(session: AsyncSession, *, reviewed: bool) -> list[tuple[FarmerAppeal, str]]:
    statement = (
        select(FarmerAppeal, Farmer.display_name)
        .join(Farmer, Farmer.id == FarmerAppeal.farmer_id)
        .where(FarmerAppeal.decision.is_not(None) if reviewed else FarmerAppeal.decision.is_(None))
        .order_by(FarmerAppeal.created_at.desc() if reviewed else FarmerAppeal.created_at.asc())
        .limit(50)
    )
    return [(appeal, name) for appeal, name in (await session.execute(statement))]


async def decide(
    session: AsyncSession, appeal_id: UUID, reviewer_id: UUID, data: AppealDecisionIn
) -> tuple[FarmerAppeal, str]:
    farmer_id = await session.scalar(
        select(FarmerAppeal.farmer_id).where(FarmerAppeal.id == appeal_id)
    )
    if farmer_id is None:
        raise HTTPException(404, "not_found")
    farmer = await session.get(Farmer, farmer_id, with_for_update=True)
    appeal = await session.get(FarmerAppeal, appeal_id, with_for_update=True)
    if farmer is None or appeal is None:
        raise HTTPException(404, "not_found")
    if appeal.decision is not None:
        raise HTTPException(409, "already_reviewed")
    if data.decision == "reinstate":
        if farmer.status != appeal.farmer_status:
            raise HTTPException(409, "farmer_status_changed")
        farmer.status = "active"
    appeal.decision = data.decision
    appeal.review_note = data.note
    appeal.reviewed_by = reviewer_id
    appeal.reviewed_at = datetime.now(UTC)
    await session.flush()
    return appeal, farmer.display_name
