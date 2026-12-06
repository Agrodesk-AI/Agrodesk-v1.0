"""Used tractor / implement stock.

status: available -> reserved -> sold
        available | reserved -> withdrawn -> available
        reserved -> available (release)

Selling records the agreed price and what the customer paid; any balance
becomes a `tractor_balance` due (dues_service) with a recovery follow-up.
Agrodesk never handles the money.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import media
from app.core.business_hours import IST
from app.core.config import settings
from app.models import CustomerDue, StockPhoto, UsedStock
from app.schemas.stock import ReserveIn, SellIn, StockCreateIn, StockUpdateIn
from app.services import dues_service
from app.services.service_job_service import ServiceError, resolve_customer, today_ist

TRANSITIONS: dict[str, set[str]] = {
    "available": {"reserved", "sold", "withdrawn"},
    "reserved": {"available", "sold", "withdrawn"},
    "withdrawn": {"available"},
    "sold": set(),
}
OPEN = ("available", "reserved")
AGED_DAYS = 90


def _check(stock: UsedStock, to: str) -> None:
    if to not in TRANSITIONS[stock.status]:
        raise ServiceError(f"invalid_transition:{stock.status}->{to}", 409)


def _clean_reg(reg: str | None) -> str | None:
    return (reg or "").strip().upper() or None


async def create(
    session: AsyncSession, *, dealer_id: UUID, actor_id: UUID, data: StockCreateIn
) -> UsedStock:
    if data.acquired_on and data.acquired_on > today_ist():
        raise ServiceError("acquired_in_future")
    row = UsedStock(
        dealer_id=dealer_id,
        kind=data.kind,
        brand=data.brand.strip(),
        model=data.model.strip(),
        year=data.year,
        hours=data.hours,
        hp=data.hp,
        registration_no=_clean_reg(data.registration_no),
        condition=data.condition,
        description=data.description,
        asking_price=data.asking_price,
        purchase_price=data.purchase_price,
        acquired_on=data.acquired_on or today_ist(),
        created_by=actor_id,
    )
    session.add(row)
    await session.flush()
    from app.services.stock_match_service import auto_tasks_for_stock

    await auto_tasks_for_stock(session, row)
    return row


async def update(session: AsyncSession, stock: UsedStock, data: StockUpdateIn) -> UsedStock:
    if stock.status == "sold":
        raise ServiceError("stock_sold", 409)
    changed = data.model_dump(exclude_unset=True)
    if "registration_no" in changed:
        changed["registration_no"] = _clean_reg(changed["registration_no"])
    for k, v in changed.items():
        setattr(stock, k, v)
    await session.flush()
    return stock


async def reserve(
    session: AsyncSession, *, stock: UsedStock, data: ReserveIn, now: datetime | None = None
) -> UsedStock:
    _check(stock, "reserved")
    today = today_ist(now)
    until = data.until or today + timedelta(days=7)
    if until < today:
        raise ServiceError("reserve_until_past")
    customer = await resolve_customer(session, stock.dealer_id, data.customer)
    stock.reserved_customer_id = customer.id
    stock.reserved_until = until
    stock.status = "reserved"
    await session.flush()
    return stock


async def release(session: AsyncSession, *, stock: UsedStock) -> UsedStock:
    _check(stock, "available")
    stock.status = "available"
    stock.reserved_customer_id = None
    stock.reserved_until = None
    stock.withdrawn_reason = None
    await session.flush()
    return stock


async def withdraw(session: AsyncSession, *, stock: UsedStock, reason: str) -> UsedStock:
    _check(stock, "withdrawn")
    stock.status = "withdrawn"
    stock.withdrawn_reason = reason
    stock.reserved_customer_id = None
    stock.reserved_until = None
    await session.flush()
    return stock


async def sell(
    session: AsyncSession,
    *,
    stock: UsedStock,
    actor_id: UUID,
    data: SellIn,
    now: datetime | None = None,
) -> UsedStock:
    now = now or datetime.now(UTC)
    _check(stock, "sold")
    if data.amount_received > data.sold_price:
        raise ServiceError("received_exceeds_price")
    today = today_ist(now)
    due_on = data.balance_due_on or today + timedelta(days=30)
    balance = Decimal(data.sold_price) - Decimal(data.amount_received)
    if balance > 0 and due_on < today:
        raise ServiceError("balance_due_in_past")
    customer = await resolve_customer(session, stock.dealer_id, data.customer)
    stock.status = "sold"
    stock.sold_customer_id = customer.id
    stock.sold_price = data.sold_price
    stock.sold_at = now
    stock.reserved_until = None
    await session.flush()
    if balance > 0:
        label = f"Used {stock.brand} {stock.model}"
        if stock.registration_no:
            label += f" · {stock.registration_no}"
        await dues_service.create_due_row(
            session,
            dealer_id=stock.dealer_id,
            customer_id=customer.id,
            kind="tractor_balance" if stock.kind == "tractor" else "implement",
            amount=balance,
            due_on=due_on,
            description=label,
            assigned_user_id=None,
            created_by=actor_id,
            stock_id=stock.id,
            now=now,
        )
    return stock


async def linked_due_id(session: AsyncSession, stock_id: UUID) -> UUID | None:
    return await session.scalar(select(CustomerDue.id).where(CustomerDue.stock_id == stock_id))


# ---------------- photos ----------------


async def add_photo(session: AsyncSession, *, stock: UsedStock, raw: bytes) -> StockPhoto:
    if stock.status == "sold":
        raise ServiceError("stock_sold", 409)
    count = await session.scalar(select(func.count()).where(StockPhoto.stock_id == stock.id))
    if count >= settings.stock_max_photos:
        raise ServiceError("too_many_photos", 409)
    try:
        img = media.clean_image(raw)
    except media.MediaError as e:
        raise ServiceError(e.code) from None
    key = f"{stock.dealer_id}/{uuid.uuid4()}.jpg"
    media.get_storage().put(key, img.data)
    photo = StockPhoto(
        dealer_id=stock.dealer_id,
        stock_id=stock.id,
        storage_key=key,
        width=img.width,
        height=img.height,
        bytes=len(img.data),
        sort=count,
    )
    session.add(photo)
    try:
        await session.flush()
    except Exception:
        media.get_storage().delete(key)  # don't leave an orphan file if the row fails
        raise
    return photo


async def delete_photo(session: AsyncSession, photo: StockPhoto) -> None:
    key = photo.storage_key
    await session.delete(photo)
    await session.flush()
    # File removal after the row is gone; a crash here leaves a harmless orphan file.
    media.get_storage().delete(key)


async def make_cover(session: AsyncSession, stock: UsedStock, photo_id: UUID) -> None:
    photos = (
        await session.scalars(
            select(StockPhoto).where(StockPhoto.stock_id == stock.id).order_by(StockPhoto.sort)
        )
    ).all()
    if photo_id not in {p.id for p in photos}:
        raise ServiceError("photo_not_found", 404)
    ordered = sorted(photos, key=lambda p: (p.id != photo_id, p.sort))
    for i, p in enumerate(ordered):
        p.sort = i
    await session.flush()


# ---------------- reads ----------------


def days_in_stock(stock: UsedStock, today: date) -> int:
    end = stock.sold_at.date() if stock.sold_at else today
    return max(0, (end - stock.acquired_on).days)


async def summary(session: AsyncSession, dealer_id: UUID, now: datetime | None = None) -> dict:
    """Stock totals including ageing buckets for open items."""
    today = today_ist(now)
    month_start = datetime.combine(today.replace(day=1), datetime.min.time(), tzinfo=IST)
    aged_cutoff = today - timedelta(days=AGED_DAYS)
    is_open = UsedStock.status.in_(OPEN)
    cut_30 = today - timedelta(days=30)
    cut_60 = today - timedelta(days=60)
    cut_90 = today - timedelta(days=90)
    r = (
        await session.execute(
            select(
                func.count().filter(UsedStock.status == "available"),
                func.count().filter(UsedStock.status == "reserved"),
                func.coalesce(func.sum(UsedStock.asking_price).filter(is_open), 0),
                func.count().filter(is_open, UsedStock.acquired_on <= aged_cutoff),
                func.count().filter(UsedStock.status == "sold", UsedStock.sold_at >= month_start),
                func.coalesce(
                    func.sum(UsedStock.sold_price).filter(
                        UsedStock.status == "sold", UsedStock.sold_at >= month_start
                    ),
                    0,
                ),
                # ageing buckets (open items only)
                func.count().filter(is_open, UsedStock.acquired_on > cut_30),
                func.count().filter(
                    is_open, UsedStock.acquired_on <= cut_30, UsedStock.acquired_on > cut_60
                ),
                func.count().filter(
                    is_open, UsedStock.acquired_on <= cut_60, UsedStock.acquired_on > cut_90
                ),
                func.count().filter(is_open, UsedStock.acquired_on <= cut_90),
            ).where(UsedStock.dealer_id == dealer_id)
        )
    ).one()
    return {
        "available": r[0],
        "reserved": r[1],
        "stock_value": Decimal(r[2]),
        "aged_90": r[3],
        "ageing": {"fresh": r[6], "mid": r[7], "old": r[8], "critical": r[9]},
        "sold_this_month": r[4],
        "sold_value_this_month": Decimal(r[5]),
    }
