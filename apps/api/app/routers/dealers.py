from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import require_role
from app.deps.db import get_session_platform
from app.models import Dealer, DealerServiceArea, LeadRoute, Tehsil, User
from app.schemas.dealer import DealerCreateIn, DealerOut, DealerWithOwner
from app.services import dealer_service

router = APIRouter(prefix="/v1/admin/dealers", tags=["admin"])


@router.post("", response_model=DealerWithOwner, status_code=status.HTTP_201_CREATED)
async def create_dealer(
    body: DealerCreateIn,
    _: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
) -> DealerWithOwner:
    try:
        dealer, owner = await dealer_service.create_dealer_with_owner(session, body)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad_phone") from None
    return DealerWithOwner(
        dealer=DealerOut(
            id=dealer.id,
            name=dealer.name,
            brands=dealer.brands,
            city=dealer.city,
            district=dealer.district,
            state=dealer.state,
            default_language=dealer.default_language,
            status=dealer.status,
        ),
        owner_id=owner.id,
    )


class AdminDealerOut(BaseModel):
    id: UUID
    name: str
    brands: list[str]
    city: str | None
    district: str | None
    status: str
    whatsapp_number: str | None
    owner_name: str | None
    owner_phone: str | None
    verified_at: datetime | None
    home_tehsil: str | None
    service_tehsils: list[str]
    routed_30d: int
    created_at: datetime


@router.get("", response_model=list[AdminDealerOut])
async def list_dealers(
    verified: Literal["all", "yes", "no"] = "all",
    _: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
) -> list[AdminDealerOut]:
    """Admin view for verification: who they are, where they serve, recent load."""
    q = select(Dealer).order_by(Dealer.verified_at.is_not(None), Dealer.created_at.desc())
    if verified == "yes":
        q = q.where(Dealer.verified_at.is_not(None))
    elif verified == "no":
        q = q.where(Dealer.verified_at.is_(None))
    dealers = (await session.scalars(q.limit(500))).all()
    ids = [d.id for d in dealers]
    owners = (
        {
            u.dealer_id: u
            for u in (
                await session.scalars(
                    select(User)
                    .where(User.dealer_id.in_(ids), User.role == "owner")
                    .order_by(User.created_at)
                )
            ).all()
        }
        if ids
        else {}
    )
    areas: dict[UUID, list[tuple[str, bool]]] = {}
    if ids:
        rows = await session.execute(
            select(DealerServiceArea.dealer_id, Tehsil.name_en, DealerServiceArea.is_home)
            .join(Tehsil, Tehsil.id == DealerServiceArea.tehsil_id)
            .where(DealerServiceArea.dealer_id.in_(ids))
            .order_by(Tehsil.name_en)
        )
        for did, name, home in rows.all():
            areas.setdefault(did, []).append((name, home))
    since = datetime.now(UTC) - timedelta(days=30)
    routed = (
        dict(
            (
                await session.execute(
                    select(LeadRoute.dealer_id, func.count())
                    .where(LeadRoute.dealer_id.in_(ids), LeadRoute.created_at >= since)
                    .group_by(LeadRoute.dealer_id)
                )
            ).all()
        )
        if ids
        else {}
    )
    out = []
    for d in dealers:
        owner = owners.get(d.id)
        a = areas.get(d.id, [])
        out.append(
            AdminDealerOut(
                id=d.id,
                name=d.name,
                brands=d.brands,
                city=d.city,
                district=d.district,
                status=d.status,
                whatsapp_number=d.whatsapp_number,
                owner_name=owner.name if owner else None,
                owner_phone=owner.phone if owner else None,
                verified_at=d.verified_at,
                home_tehsil=next((n for n, h in a if h), None),
                service_tehsils=[n for n, _ in a],
                routed_30d=routed.get(d.id, 0),
                created_at=d.created_at,
            )
        )
    return out
