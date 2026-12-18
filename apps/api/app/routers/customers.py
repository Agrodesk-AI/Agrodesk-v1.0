from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.db import get_session_tenant
from app.models import Lead
from app.models.service import CustomerDue, ServiceJob
from app.models.stock import UsedStock
from app.schemas.customer import ActivityItem, CustomerCreateIn, CustomerOut, CustomerUpdateIn
from app.services import customer_service

router = APIRouter(prefix="/v1/customers", tags=["customers"])


def _out(c) -> CustomerOut:
    return CustomerOut(
        id=c.id,
        dealer_id=c.dealer_id,
        name=c.name,
        phone=c.phone,
        language=c.language,
        village=c.village,
        farm_size_acres=c.farm_size_acres,
        crop=c.crop,
        notes=c.notes,
        consent_whatsapp=c.consent_whatsapp,
        consent_call=c.consent_call,
        opted_out_at=c.opted_out_at,
    )


@router.post("", response_model=CustomerOut)
async def create_or_get(
    body: CustomerCreateIn,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> CustomerOut:
    dealer_id = principal["dealer_id"]
    if not dealer_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "no_dealer_scope")
    try:
        cust, _ = await customer_service.create_or_get_by_phone(session, UUID(dealer_id), body)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad_phone") from None
    return _out(cust)


@router.get("/{customer_id}", response_model=CustomerOut)
async def get_customer(
    customer_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> CustomerOut:
    cust = await customer_service.get(session, customer_id)
    if cust is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return _out(cust)


@router.patch("/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: UUID,
    body: CustomerUpdateIn,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> CustomerOut:
    cust = await customer_service.get(session, customer_id)
    if cust is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    cust = await customer_service.update(session, cust, body)
    return _out(cust)


@router.post("/{customer_id}/opt-out", response_model=CustomerOut)
async def opt_out(
    customer_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> CustomerOut:
    cust = await customer_service.get(session, customer_id)
    if cust is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    cust = await customer_service.opt_out(session, cust)
    return _out(cust)


@router.get("/{customer_id}/activity", response_model=list[ActivityItem])
async def customer_activity(
    customer_id: UUID,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[ActivityItem]:
    """Unified activity timeline for a customer: leads, jobs, dues, stock."""
    cust = await customer_service.get(session, customer_id)
    if cust is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")

    items: list[ActivityItem] = []

    # Leads
    leads = (
        await session.scalars(
            select(Lead).where(Lead.customer_id == customer_id).order_by(Lead.created_at.desc())
        )
    ).all()
    for ld in leads:
        items.append(
            ActivityItem(
                kind="lead",
                title=ld.model_interest or ld.source,
                subtitle=ld.source,
                status=ld.stage,
                entity_id=ld.id,
                at=ld.created_at,
            )
        )

    # Service jobs
    jobs = (
        await session.scalars(
            select(ServiceJob)
            .where(ServiceJob.customer_id == customer_id)
            .order_by(ServiceJob.created_at.desc())
        )
    ).all()
    for j in jobs:
        items.append(
            ActivityItem(
                kind="job",
                title=f"#{j.job_no} {j.tractor_model}",
                subtitle=j.complaint[:80] if j.complaint else None,
                status=j.status,
                amount=j.final_amount,
                entity_id=j.id,
                at=j.created_at,
            )
        )

    # Dues
    dues = (
        await session.scalars(
            select(CustomerDue)
            .where(CustomerDue.customer_id == customer_id)
            .order_by(CustomerDue.created_at.desc())
        )
    ).all()
    for d in dues:
        items.append(
            ActivityItem(
                kind="due",
                title=d.kind,
                subtitle=d.description[:80] if d.description else None,
                status=d.status,
                amount=d.balance,
                entity_id=d.id,
                at=d.created_at,
            )
        )

    # Stock (reserved or sold to customer)
    stocks = (
        await session.scalars(
            select(UsedStock).where(
                (UsedStock.reserved_customer_id == customer_id)
                | (UsedStock.sold_customer_id == customer_id)
            )
        )
    ).all()
    for s in stocks:
        items.append(
            ActivityItem(
                kind="stock",
                title=f"{s.brand} {s.model}",
                status=s.status,
                amount=s.asking_price,
                entity_id=s.id,
                at=s.created_at,
            )
        )

    items.sort(key=lambda x: x.at, reverse=True)
    return items
