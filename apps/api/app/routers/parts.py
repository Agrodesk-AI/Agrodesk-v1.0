"""Parts inventory CRUD (owner + service staff)."""

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.schemas.parts import (
    PartCreateIn,
    PartListOut,
    PartOut,
    PartUpdateIn,
    RestockIn,
)
from app.services import parts_inventory_service as svc
from app.services.service_job_service import ServiceError

router = APIRouter(prefix="/v1/parts", tags=["parts"])

workshop = require_role("owner", "service")
owner_only = require_role("owner")


def _raise(e: ServiceError):
    raise HTTPException(e.status, e.code) from None


def _out(row, is_owner: bool) -> PartOut:
    return PartOut(
        id=row.id,
        part_no=row.part_no,
        description=row.description,
        unit_price=row.unit_price,
        cost_price=row.cost_price if is_owner else None,
        qty_on_hand=row.qty_on_hand,
        min_qty=row.min_qty,
        low_stock=Decimal(row.min_qty) > 0 and Decimal(row.qty_on_hand) <= Decimal(row.min_qty),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("")
async def list_parts(
    q: str | None = Query(default=None, max_length=100),
    low_stock: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> PartListOut:
    is_owner = principal["role"] == "owner"
    rows, total = await svc.list_parts(
        session, q=q, low_stock=low_stock, limit=limit, offset=offset
    )
    lsc = await svc.low_stock_count(session)
    return PartListOut(
        items=[_out(r, is_owner) for r in rows],
        total=total,
        low_stock_count=lsc,
    )


@router.post("", status_code=201)
async def create_part(
    body: PartCreateIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> PartOut:
    is_owner = principal["role"] == "owner"
    try:
        row = await svc.create_part(session, dealer_id=UUID(principal["dealer_id"]), data=body)
    except ServiceError as e:
        _raise(e)
    await session.commit()
    return _out(row, is_owner)


@router.get("/{part_id}")
async def get_part(
    part_id: UUID,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> PartOut:
    is_owner = principal["role"] == "owner"
    try:
        row = await svc.get_part(session, part_id)
    except ServiceError as e:
        _raise(e)
    return _out(row, is_owner)


@router.patch("/{part_id}")
async def update_part(
    part_id: UUID,
    body: PartUpdateIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> PartOut:
    is_owner = principal["role"] == "owner"
    try:
        row = await svc.update_part(session, part_id, data=body, is_owner=is_owner)
    except ServiceError as e:
        _raise(e)
    await session.commit()
    return _out(row, is_owner)


@router.post("/{part_id}/restock")
async def restock_part(
    part_id: UUID,
    body: RestockIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> PartOut:
    is_owner = principal["role"] == "owner"
    try:
        row = await svc.restock(session, part_id, body.qty)
    except ServiceError as e:
        _raise(e)
    await session.commit()
    return _out(row, is_owner)
