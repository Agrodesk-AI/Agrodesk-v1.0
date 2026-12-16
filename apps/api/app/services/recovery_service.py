"""Automated money recovery: scoring, strategy, execution.

Rules-based recovery agent. Runs via sweep_recovery() Celery beat task.
Sends WhatsApp nudges through outbox, creates staff tasks through dues_service,
reassigns to owner on escalation. Never collects money.
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CustomerDue, Task, User
from app.services import dues_service, outbox_service

log = logging.getLogger(__name__)

MIN_NUDGE_GAP_DAYS = 3
MAX_NUDGES_PER_BUCKET = 2

STRATEGY_MAP = {
    "0_30": "nudge",
    "31_60": "remind",
    "61_90": "escalate",
    "90_plus": "flag",
}

TEMPLATES = {
    "nudge": "recovery_nudge",
    "remind": "recovery_remind",
}


def recovery_score(
    days_over: int,
    balance: Decimal,
    amount: Decimal,
    broken_promises: int,
    nudge_count: int,
) -> int:
    """0–100 score. Higher = more urgent recovery action needed."""
    days_pct = min(days_over / 90, 1.0) * 40
    bal_pct = (float(balance) / float(amount) if amount else 0) * 20
    promise_pct = min(broken_promises / 3, 1.0) * 20
    nudge_pct = min(nudge_count / 5, 1.0) * 20
    return int(days_pct + bal_pct + promise_pct + nudge_pct)


def pick_strategy(bucket: str) -> str | None:
    return STRATEGY_MAP.get(bucket)


def _should_skip(due: CustomerDue, today: date) -> bool:
    """Cooldown and skip rules."""
    if due.disputed:
        return True
    if due.promised_on and due.promised_on >= today:
        return True
    if due.last_nudge_at:
        days_since = (datetime.now(UTC) - due.last_nudge_at).days
        if days_since < MIN_NUDGE_GAP_DAYS:
            return True
    return False


def _bucket_nudge_limit(due: CustomerDue, bucket: str) -> bool:
    """True if due has hit max nudges for current bucket."""
    # nudge_count tracks total; each bucket escalates at MAX_NUDGES_PER_BUCKET
    bucket_idx = {"0_30": 0, "31_60": 1, "61_90": 2, "90_plus": 3}.get(bucket, 0)
    max_for_bucket = MAX_NUDGES_PER_BUCKET * (bucket_idx + 1)
    return due.nudge_count >= max_for_bucket


async def execute_strategy(
    session: AsyncSession,
    *,
    due: CustomerDue,
    strategy: str,
    now: datetime,
) -> str:
    """Execute recovery strategy. Returns action taken."""
    if strategy == "nudge":
        return await _send_nudge(session, due, "recovery_nudge", now)

    if strategy == "remind":
        return await _send_nudge(session, due, "recovery_remind", now)

    if strategy == "escalate":
        return await _escalate_to_owner(session, due, now)

    if strategy == "flag":
        return _flag_write_off(due)

    return "no_action"


async def _send_nudge(
    session: AsyncSession,
    due: CustomerDue,
    template: str,
    now: datetime,
) -> str:
    today = now.date()
    days_over = dues_service.days_overdue(due.due_on, today)
    vars_ = {
        "customer_name": "",  # filled by outbox dispatch from customer record
        "amount": str(due.balance),
        "due_date": str(due.due_on),
        "days_overdue": str(days_over),
    }
    await outbox_service.enqueue(
        session,
        dealer_id=due.dealer_id,
        customer_id=due.customer_id,
        kind="wa_template",
        payload={"template_name": template, "template_vars": vars_},
        idempotency_key=f"recovery:{due.id}:{template}:{today}",
    )
    due.last_nudge_at = now
    due.nudge_count = (due.nudge_count or 0) + 1
    return f"sent_{template}"


async def _escalate_to_owner(
    session: AsyncSession,
    due: CustomerDue,
    now: datetime,
) -> str:
    """Reassign to owner + send staff alert."""
    owner_id = await session.scalar(
        select(User.id).where(
            User.dealer_id == due.dealer_id, User.role == "owner", User.active.is_(True)
        )
    )
    if owner_id is None:
        return "no_owner"

    previous_id = due.assigned_user_id
    due.assigned_user_id = owner_id

    # reassign pending tasks
    pending = await session.scalars(
        select(Task).where(Task.due_id == due.id, Task.status == "pending")
    )
    for t in pending:
        t.user_id = owner_id

    # alert owner via outbox
    await outbox_service.enqueue_to_user(
        session,
        dealer_id=due.dealer_id,
        user_id=owner_id,
        template_name="recovery_escalate_owner",
        template_vars={
            "due_description": due.description or due.kind,
            "amount": str(due.balance),
            "customer_name": "",
            "previous_assignee": str(previous_id or ""),
        },
        idempotency_key=f"recovery:escalate:{due.id}:{now.date()}",
    )
    due.last_nudge_at = now
    due.nudge_count = (due.nudge_count or 0) + 1
    return "escalated_to_owner"


def _flag_write_off(due: CustomerDue) -> str:
    if due.write_off_candidate:
        return "already_flagged"
    due.write_off_candidate = True
    return "flagged_write_off"


async def process_due(
    session: AsyncSession,
    due: CustomerDue,
    now: datetime,
) -> str:
    """Score, pick strategy, execute for one due. Returns action taken."""
    today = now.date()

    if _should_skip(due, today):
        return "skipped"

    bkt = dues_service.bucket(due.due_on, today)
    if bkt == "not_due":
        return "not_due"

    strategy = pick_strategy(bkt)
    if strategy is None:
        return "no_strategy"

    # auto-escalate if hit nudge limit for bucket
    if strategy in ("nudge", "remind") and _bucket_nudge_limit(due, bkt):
        strategy = "escalate"

    return await execute_strategy(session, due=due, strategy=strategy, now=now)
