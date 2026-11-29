"""Parts inventory: CRUD, restock, and auto-deduction on job card lines."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PartsInventory
from app.services.service_job_service import ServiceError

ZERO = Decimal("0.00")


async def list_parts(
    s: AsyncSession,
    *,
    q: str | None = None,
    low_stock: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[PartsInventory], int]:
    base = select(PartsInventory)
    if q:
        like = f"%{q.strip()}%"
        base = base.where(
            PartsInventory.part_no.ilike(like) | PartsInventory.description.ilike(like)
        )
    if low_stock:
        base = base.where(PartsInventory.qty_on_hand <= PartsInventory.min_qty)
    count = await s.scalar(select(func.count()).select_from(base.subquery()))
    rows = list(
        (
            await s.scalars(base.order_by(PartsInventory.description).offset(offset).limit(limit))
        ).all()
    )
    return rows, count or 0


async def get_part(s: AsyncSession, part_id: UUID) -> PartsInventory:
    row = await s.get(PartsInventory, part_id)
    if row is None:
        raise ServiceError("part_not_found", 404)
    return row


async def create_part(s: AsyncSession, *, dealer_id: UUID, data) -> PartsInventory:
    pno = data.part_no.strip().upper()
    existing = await s.scalar(
        select(PartsInventory).where(
            PartsInventory.dealer_id == dealer_id,
            func.upper(PartsInventory.part_no) == pno,
        )
    )
    if existing:
        raise ServiceError("duplicate_part_no", 409)
    row = PartsInventory(
        dealer_id=dealer_id,
        part_no=pno,
        description=data.description.strip(),
        unit_price=data.unit_price,
        cost_price=getattr(data, "cost_price", None),
        qty_on_hand=data.qty_on_hand,
        min_qty=data.min_qty,
    )
    s.add(row)
    await s.flush()
    return row


async def update_part(s: AsyncSession, part_id: UUID, *, data, is_owner: bool) -> PartsInventory:
    row = await get_part(s, part_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        if k == "cost_price" and not is_owner:
            continue
        if k == "part_no" and v is not None:
            v = v.strip().upper()
        elif k == "description" and v is not None:
            v = v.strip()
        setattr(row, k, v)
    row.updated_at = datetime.now(UTC)
    await s.flush()
    return row


async def restock(s: AsyncSession, part_id: UUID, qty: Decimal) -> PartsInventory:
    row = await get_part(s, part_id)
    row.qty_on_hand = Decimal(row.qty_on_hand) + qty
    row.updated_at = datetime.now(UTC)
    await s.flush()
    return row


async def deduct_for_line(s: AsyncSession, dealer_id: UUID, part_no: str, qty: Decimal) -> bool:
    """Deduct qty from inventory if part exists and has enough stock.

    Returns True if deducted.
    """
    if not part_no:
        return False
    row = await s.scalar(
        select(PartsInventory).where(
            PartsInventory.dealer_id == dealer_id,
            func.upper(PartsInventory.part_no) == part_no.strip().upper(),
        )
    )
    if row is None:
        return False
    if Decimal(row.qty_on_hand) < qty:
        return False
    row.qty_on_hand = Decimal(row.qty_on_hand) - qty
    row.updated_at = datetime.now(UTC)
    await s.flush()
    return True


async def restore_for_line(s: AsyncSession, dealer_id: UUID, part_no: str, qty: Decimal) -> None:
    """Restore qty when a job card line is deleted."""
    if not part_no:
        return
    row = await s.scalar(
        select(PartsInventory).where(
            PartsInventory.dealer_id == dealer_id,
            func.upper(PartsInventory.part_no) == part_no.strip().upper(),
        )
    )
    if row is None:
        return
    row.qty_on_hand = Decimal(row.qty_on_hand) + qty
    row.updated_at = datetime.now(UTC)
    await s.flush()


async def low_stock_count(s: AsyncSession) -> int:
    return (
        await s.scalar(
            select(func.count()).select_from(
                select(PartsInventory)
                .where(PartsInventory.qty_on_hand <= PartsInventory.min_qty)
                .where(PartsInventory.min_qty > 0)
                .subquery()
            )
        )
        or 0
    )
