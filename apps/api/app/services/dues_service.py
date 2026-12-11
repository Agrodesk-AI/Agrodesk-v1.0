"""Dues ledger + recovery follow-ups.

Agrodesk never collects money (design v1 trade-off 11). A due is what a
customer owes the dealer; staff record payments after the fact. Every open due
has exactly one pending `dues_followup` task for its recovery person, so it
shows on their Today list until it is settled or written off.

Follow-up outcomes:
  not_picked       -> try again tomorrow
  promised_to_pay  -> promised_on = chosen date; next follow-up on that date
  paid             -> staff then record the payment; if a balance remains,
                      follow up again in 7 days
  refused          -> retry in 3 days
  dispute          -> flagged; next follow-up goes to the owner in 1 day
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.business_hours import IST
from app.models import CustomerDue, DuePayment, Task, User
from app.schemas.service import DueCreateIn, DueUpdateIn, PaymentIn
from app.services.service_job_service import (
    ServiceError,
    at_work_hour,
    check_assignee,
    resolve_customer,
    skip_pending_tasks,
    today_ist,
)

DUES_OUTCOMES = {"not_picked", "promised_to_pay", "paid", "refused", "dispute"}
RECOVERY_ROLES = {"owner", "recovery"}
BUCKETS = ("not_due", "0_30", "31_60", "61_90", "90_plus")


def days_overdue(due_on: date, today: date) -> int:
    return max(0, (today - due_on).days)


def bucket(due_on: date, today: date) -> str:
    d = (today - due_on).days
    if d < 0:
        return "not_due"
    if d <= 30:
        return "0_30"
    if d <= 60:
        return "31_60"
    if d <= 90:
        return "61_90"
    return "90_plus"


async def _default_assignee(session: AsyncSession, dealer_id: UUID) -> UUID | None:
    """Recovery person with the fewest open dues; else the owner."""
    open_count = (
        select(func.count())
        .where(CustomerDue.assigned_user_id == User.id, CustomerDue.status == "open")
        .correlate(User)
        .scalar_subquery()
    )
    return await session.scalar(
        select(User.id)
        .where(User.dealer_id == dealer_id, User.active.is_(True), User.role.in_(RECOVERY_ROLES))
        .order_by(case((User.role == "recovery", 0), else_=1), open_count, User.created_at)
        .limit(1)
    )


def _followup(due: CustomerDue, user_id: UUID, at: datetime) -> Task:
    return Task(
        dealer_id=due.dealer_id, due_id=due.id, user_id=user_id, due_at=at, type="dues_followup"
    )


async def create_due_row(
    session: AsyncSession,
    *,
    dealer_id: UUID,
    customer_id: UUID,
    kind: str,
    amount: Decimal,
    due_on: date,
    description: str | None,
    assigned_user_id: UUID | None,
    created_by: UUID | None,
    service_job_id: UUID | None = None,
    stock_id: UUID | None = None,
    now: datetime | None = None,
) -> CustomerDue:
    now = now or datetime.now(UTC)
    assignee = assigned_user_id or await _default_assignee(session, dealer_id) or created_by
    due = CustomerDue(
        dealer_id=dealer_id,
        customer_id=customer_id,
        service_job_id=service_job_id,
        stock_id=stock_id,
        kind=kind,
        description=description,
        amount=amount,
        balance=amount,
        due_on=due_on,
        assigned_user_id=assignee,
        created_by=created_by,
    )
    session.add(due)
    await session.flush()
    if assignee is not None:
        session.add(_followup(due, assignee, at_work_hour(due_on, now)))
    return due


async def create_due(
    session: AsyncSession, *, dealer_id: UUID, actor_id: UUID, data: DueCreateIn
) -> CustomerDue:
    customer = await resolve_customer(session, dealer_id, data.customer)
    await check_assignee(session, dealer_id, data.assigned_user_id, RECOVERY_ROLES)
    return await create_due_row(
        session,
        dealer_id=dealer_id,
        customer_id=customer.id,
        kind=data.kind,
        amount=data.amount,
        due_on=data.due_on,
        description=data.description,
        assigned_user_id=data.assigned_user_id,
        created_by=actor_id,
    )


def _require_open(due: CustomerDue) -> None:
    if due.status != "open":
        raise ServiceError(f"due_{due.status}", 409)


async def update_due(session: AsyncSession, due: CustomerDue, data: DueUpdateIn) -> CustomerDue:
    _require_open(due)
    changed = data.model_dump(exclude_unset=True)
    if "assigned_user_id" in changed:
        new = changed["assigned_user_id"]
        await check_assignee(session, due.dealer_id, new, RECOVERY_ROLES)
        if new is not None and new != due.assigned_user_id:
            # hand the pending follow-up over with the due
            pending = await session.scalars(
                select(Task).where(Task.due_id == due.id, Task.status == "pending")
            )
            for t in pending:
                t.user_id = new
    for k, v in changed.items():
        setattr(due, k, v)
    await session.flush()
    return due


async def record_payment(
    session: AsyncSession,
    *,
    due: CustomerDue,
    actor_id: UUID,
    data: PaymentIn,
    now: datetime | None = None,
) -> DuePayment:
    now = now or datetime.now(UTC)
    _require_open(due)
    if data.amount > due.balance:
        raise ServiceError("payment_exceeds_balance")
    received_on = data.received_on or today_ist(now)
    if received_on > today_ist(now):
        raise ServiceError("payment_in_future")
    pay = DuePayment(
        dealer_id=due.dealer_id,
        due_id=due.id,
        amount=data.amount,
        mode=data.mode,
        reference=data.reference,
        received_on=received_on,
        recorded_by=actor_id,
    )
    session.add(pay)
    due.balance = Decimal(due.balance) - data.amount
    due.last_contact_at = now
    if due.balance == 0:
        due.status = "settled"
        due.closed_at = now
        due.promised_on = None
        await skip_pending_tasks(session, now, due_id=due.id)
    await session.flush()
    return pay


async def write_off(
    session: AsyncSession, *, due: CustomerDue, reason: str, now: datetime | None = None
) -> CustomerDue:
    now = now or datetime.now(UTC)
    _require_open(due)
    due.status = "written_off"
    due.write_off_reason = reason
    due.closed_at = now
    await skip_pending_tasks(session, now, due_id=due.id)
    await session.flush()
    return due


async def apply_outcome(
    session: AsyncSession,
    *,
    task: Task,
    outcome: str,
    next_action_at: datetime | None,
    now: datetime,
) -> None:
    due = await session.get(CustomerDue, task.due_id)
    if due is None or due.status != "open":
        return
    due.last_contact_at = now
    user_id = task.user_id
    if outcome == "promised_to_pay":
        if next_action_at is None:
            raise ServiceError("promise_date_required")
        due.promised_on = next_action_at.astimezone(IST).date()
        at = next_action_at
    elif outcome == "dispute":
        due.disputed = True
        owner = await session.scalar(
            select(User.id).where(
                User.dealer_id == due.dealer_id, User.role == "owner", User.active.is_(True)
            )
        )
        user_id = owner or user_id
        at = next_action_at or now + timedelta(days=1)
    else:
        at = next_action_at or suggest(outcome, now)
    if at is not None:
        session.add(_followup(due, user_id, at))


def suggest(outcome: str, now: datetime) -> datetime | None:
    return {
        "not_picked": now + timedelta(days=1),
        "paid": now + timedelta(days=7),  # only if a balance remains after the payment
        "refused": now + timedelta(days=3),
        "dispute": now + timedelta(days=1),
    }.get(outcome)


async def ensure_followup_after_payment(
    session: AsyncSession, due: CustomerDue, now: datetime | None = None
) -> None:
    """A part payment must not leave an open due with no pending follow-up."""
    now = now or datetime.now(UTC)
    if due.status != "open" or due.assigned_user_id is None:
        return
    has = await session.scalar(
        select(func.count()).where(Task.due_id == due.id, Task.status == "pending")
    )
    if not has:
        session.add(_followup(due, due.assigned_user_id, now + timedelta(days=7)))
        await session.flush()


# ---------------- reads ----------------


async def summary(session: AsyncSession, dealer_id: UUID, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    today = today_ist(now)
    month_start = today.replace(day=1)
    rows = (
        await session.execute(
            select(CustomerDue.due_on, CustomerDue.balance, CustomerDue.promised_on).where(
                CustomerDue.dealer_id == dealer_id, CustomerDue.status == "open"
            )
        )
    ).all()
    buckets = {b: [0, Decimal(0)] for b in BUCKETS}
    overdue = promised = Decimal(0)
    for due_on, bal, promised_on in rows:
        b = bucket(due_on, today)
        buckets[b][0] += 1
        buckets[b][1] += bal
        if b != "not_due":
            overdue += bal
        if promised_on is not None and today <= promised_on <= today + timedelta(days=7):
            promised += bal
    collected = await session.scalar(
        select(func.coalesce(func.sum(DuePayment.amount), 0)).where(
            DuePayment.dealer_id == dealer_id, DuePayment.received_on >= month_start
        )
    )
    return {
        "open_count": len(rows),
        "outstanding": sum((b[1] for b in buckets.values()), Decimal(0)),
        "overdue": overdue,
        "promised_this_week": promised,
        "collected_this_month": Decimal(collected),
        "buckets": [{"bucket": k, "count": v[0], "balance": v[1]} for k, v in buckets.items()],
    }
