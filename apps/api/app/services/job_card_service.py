"""Job card line items: parts / labour / other, discount, totals, parts suggestions.

Once a job has lines, its bill is the line total minus the discount, and delivery uses that
number (a typed final amount must agree). Jobs without lines keep the typed bill (D2 flow).
This is a job card / workshop bill, not a GST tax invoice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import ServiceJob, ServiceJobLine
from app.services.service_job_service import ACTIVE, ServiceError

MAX_LINES = 60
ZERO = Decimal("0.00")


def _q2(v: Decimal) -> Decimal:
    return Decimal(v).quantize(Decimal("0.01"))


@dataclass
class Totals:
    parts: Decimal
    labour: Decimal
    other: Decimal
    subtotal: Decimal
    discount: Decimal
    total: Decimal


def line_amount(ln: ServiceJobLine) -> Decimal:
    return _q2(Decimal(ln.qty) * Decimal(ln.unit_price))


def totals(lines: list[ServiceJobLine], discount: Decimal | None) -> Totals:
    by = {"part": ZERO, "labour": ZERO, "other": ZERO}
    for ln in lines:
        by[ln.kind] += line_amount(ln)
    sub = by["part"] + by["labour"] + by["other"]
    disc = _q2(discount or ZERO)
    return Totals(by["part"], by["labour"], by["other"], sub, disc, max(sub - disc, ZERO))


async def lines_for(s: AsyncSession, job_id: UUID) -> list[ServiceJobLine]:
    return list(
        (
            await s.scalars(
                select(ServiceJobLine)
                .where(ServiceJobLine.job_id == job_id)
                .order_by(ServiceJobLine.sort, ServiceJobLine.created_at)
            )
        ).all()
    )


def _editable(job: ServiceJob) -> None:
    if job.status not in ACTIVE:
        raise ServiceError("job_closed", 409)


async def add_line(s: AsyncSession, job: ServiceJob, *, data, actor_id: UUID) -> ServiceJobLine:
    _editable(job)
    existing = await lines_for(s, job.id)
    if len(existing) >= MAX_LINES:
        raise ServiceError("too_many_lines", 409)
    ln = ServiceJobLine(
        dealer_id=job.dealer_id,
        job_id=job.id,
        kind=data.kind,
        description=data.description.strip(),
        part_no=(data.part_no or "").strip().upper() or None,
        qty=data.qty,
        unit_price=data.unit_price,
        sort=(max((x.sort for x in existing), default=-1) + 1),
        created_by=actor_id,
    )
    s.add(ln)
    await s.flush()
    if ln.kind == "part" and ln.part_no:
        from app.services.parts_inventory_service import deduct_for_line

        await deduct_for_line(s, job.dealer_id, ln.part_no, ln.qty)
    return ln


async def _line(s: AsyncSession, job: ServiceJob, line_id: UUID) -> ServiceJobLine:
    ln = await s.scalar(
        select(ServiceJobLine).where(ServiceJobLine.id == line_id, ServiceJobLine.job_id == job.id)
    )
    if ln is None:
        raise ServiceError("line_not_found", 404)
    return ln


async def update_line(s: AsyncSession, job: ServiceJob, line_id: UUID, data) -> ServiceJobLine:
    _editable(job)
    ln = await _line(s, job, line_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is None:
            if k == "part_no":
                ln.part_no = None
            continue
        if k == "description":
            v = v.strip()
        elif k == "part_no":
            v = v.strip().upper() or None
        setattr(ln, k, v)
    await s.flush()
    return ln


async def delete_line(s: AsyncSession, job: ServiceJob, line_id: UUID) -> None:
    _editable(job)
    ln = await _line(s, job, line_id)
    if ln.kind == "part" and ln.part_no:
        from app.services.parts_inventory_service import restore_for_line

        await restore_for_line(s, job.dealer_id, ln.part_no, ln.qty)
    await s.delete(ln)
    await s.flush()


async def check_discount(s: AsyncSession, job: ServiceJob, discount: Decimal) -> None:
    t = totals(await lines_for(s, job.id), ZERO)
    if discount > 0 and t.subtotal == 0:
        raise ServiceError("discount_needs_lines")
    if discount > t.subtotal:
        raise ServiceError("discount_exceeds_subtotal")


async def bill_for_delivery(
    s: AsyncSession, job: ServiceJob, typed: Decimal | None
) -> Decimal | None:
    """Line total when the job has lines (typed amount must agree), else the typed amount."""
    lines = await lines_for(s, job.id)
    if not lines:
        return typed
    t = totals(lines, job.discount_amount)
    if t.discount > t.subtotal:
        raise ServiceError("discount_exceeds_subtotal")
    if typed is not None and _q2(typed) != t.total:
        raise ServiceError("final_amount_mismatch")
    return t.total


def estimate_due_on(hour_meter: int, due_hours: int, today: date) -> date:
    """Rough calendar date for an hour-meter target (avg use per day), clamped to 1-12 months."""
    per_day = max(settings.service_avg_hours_per_day, 0.5)
    days = math.ceil((due_hours - hour_meter) / per_day)
    return today + timedelta(days=min(max(days, 7), 365))


async def suggest_parts(s: AsyncSession, q: str | None, limit: int = 10) -> list[dict]:
    """Dealer's own recent line descriptions with the last price used (RLS-scoped)."""
    last = select(
        ServiceJobLine.kind,
        ServiceJobLine.description,
        ServiceJobLine.part_no,
        ServiceJobLine.unit_price,
        ServiceJobLine.created_at,
        func.row_number()
        .over(
            partition_by=(ServiceJobLine.kind, func.lower(ServiceJobLine.description)),
            order_by=ServiceJobLine.created_at.desc(),
        )
        .label("rn"),
        func.count()
        .over(
            partition_by=(ServiceJobLine.kind, func.lower(ServiceJobLine.description)),
        )
        .label("uses"),
    )
    if q:
        like = f"%{q.strip()}%"
        last = last.where(
            ServiceJobLine.description.ilike(like) | ServiceJobLine.part_no.ilike(like)
        )
    sub = last.subquery()
    rows = (
        await s.execute(
            select(sub.c.kind, sub.c.description, sub.c.part_no, sub.c.unit_price, sub.c.uses)
            .where(sub.c.rn == 1)
            .order_by(sub.c.uses.desc(), sub.c.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "kind": r.kind,
            "description": r.description,
            "part_no": r.part_no,
            "unit_price": r.unit_price,
            "uses": r.uses,
        }
        for r in rows
    ]
