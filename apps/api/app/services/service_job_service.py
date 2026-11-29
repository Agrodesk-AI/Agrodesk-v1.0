"""Service job cards (dealer workshop).

State machine:  open -> in_progress -> ready -> delivered
                ready -> in_progress (rework)
                open | in_progress | ready -> cancelled (reason required)

Delivering a job:
- records final bill + what the customer paid at the counter; an unpaid
  balance becomes a `service_bill` due (dues_service) with a recovery task;
- if a next service date is set, schedules a staff `service_reminder` task
  3 days before it. The customer WhatsApp reminder is a separate daily sweep
  (`send_service_reminders`) and only goes to customers who consented.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.business_hours import IST
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import (
    Conversation,
    Customer,
    CustomerDue,
    Dealer,
    OutboxItem,
    ServiceJob,
    Task,
    User,
)
from app.schemas.customer import CustomerCreateIn
from app.schemas.service import CustomerRef, JobCreateIn, JobTransitionIn, JobUpdateIn
from app.security.tenant import set_tenant_context
from app.services import customer_service, outbox_service

TRANSITIONS: dict[str, set[str]] = {
    "open": {"in_progress", "cancelled"},
    "in_progress": {"ready", "cancelled"},
    "ready": {"delivered", "in_progress", "cancelled"},
    "delivered": set(),
    "cancelled": set(),
}
ACTIVE = ("open", "in_progress", "ready")
REMIND_DAYS_BEFORE = 3
REMINDER_TEMPLATE = "service_due_reminder_v1"
SERVICE_OUTCOMES = {"booked", "not_picked", "not_needed", "sold_tractor"}
WORK_HOUR = 10  # IST hour for scheduled tasks


class ServiceError(Exception):
    def __init__(self, code: str, status: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


# ---------------- shared helpers (also used by dues_service) ----------------


def today_ist(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(IST).date()


def at_work_hour(day: date, now: datetime | None = None) -> datetime:
    """10:00 IST on `day`, but never in the past (a past date means 'now')."""
    now = now or datetime.now(UTC)
    at = datetime.combine(day, time(WORK_HOUR), tzinfo=IST).astimezone(UTC)
    return max(at, now)


async def resolve_customer(session: AsyncSession, dealer_id: UUID, ref: CustomerRef) -> Customer:
    if ref.customer_id is not None:
        c = await customer_service.get(session, ref.customer_id)  # RLS: own dealer only
        if c is None:
            raise ServiceError("customer_not_found", 404)
        return c
    try:
        c, _ = await customer_service.create_or_get_by_phone(
            session, dealer_id, CustomerCreateIn(name=ref.name, phone=ref.phone)
        )
    except ValueError:
        raise ServiceError("invalid_phone") from None
    return c


async def check_assignee(
    session: AsyncSession, dealer_id: UUID, user_id: UUID | None, roles: set[str]
) -> User | None:
    if user_id is None:
        return None
    u = await session.get(User, user_id)
    if u is None or u.dealer_id != dealer_id or not u.active:
        raise ServiceError("assignee_not_found", 404)
    if u.role not in roles:
        raise ServiceError(f"assignee_role_not_allowed:{u.role}")
    return u


async def skip_pending_tasks(session: AsyncSession, now: datetime, **subject) -> None:
    ((col, value),) = subject.items()
    await session.execute(
        update(Task)
        .where(getattr(Task, col) == value, Task.status == "pending")
        .values(status="skipped", completed_at=now)
    )


# ---------------- jobs ----------------


async def _next_job_no(session: AsyncSession, dealer_id: UUID) -> int:
    current = await session.scalar(
        select(func.coalesce(func.max(ServiceJob.job_no), 0)).where(
            ServiceJob.dealer_id == dealer_id
        )
    )
    return current + 1


async def create_job(
    session: AsyncSession, *, dealer_id: UUID, actor_id: UUID, data: JobCreateIn
) -> ServiceJob:
    customer = await resolve_customer(session, dealer_id, data.customer)
    await check_assignee(session, dealer_id, data.assigned_user_id, {"owner", "service"})
    for _ in range(3):  # job_no race between two counters: unique key + retry
        try:
            async with session.begin_nested():
                job = ServiceJob(
                    dealer_id=dealer_id,
                    customer_id=customer.id,
                    job_no=await _next_job_no(session, dealer_id),
                    job_type=data.job_type,
                    tractor_model=data.tractor_model.strip(),
                    registration_no=(data.registration_no or "").strip().upper() or None,
                    hour_meter=data.hour_meter,
                    complaint=data.complaint.strip(),
                    assigned_user_id=data.assigned_user_id or actor_id,
                    promised_at=data.promised_at,
                    estimate_amount=data.estimate_amount,
                )
                session.add(job)
            return job
        except IntegrityError:
            continue
    raise ServiceError("job_no_conflict", 409)


async def update_job(session: AsyncSession, job: ServiceJob, data: JobUpdateIn) -> ServiceJob:
    if job.status not in ACTIVE:
        raise ServiceError("job_closed", 409)
    changed = data.model_dump(exclude_unset=True)
    if "assigned_user_id" in changed:
        await check_assignee(
            session, job.dealer_id, changed["assigned_user_id"], {"owner", "service"}
        )
    if changed.get("discount_amount") is not None:
        from app.services import job_card_service

        await job_card_service.check_discount(session, job, changed["discount_amount"])
    elif "discount_amount" in changed:
        changed["discount_amount"] = Decimal("0")
    for k, v in changed.items():
        setattr(job, k, v)
    await session.flush()
    return job


async def transition(
    session: AsyncSession,
    *,
    job: ServiceJob,
    actor_id: UUID,
    data: JobTransitionIn,
    now: datetime | None = None,
) -> ServiceJob:
    now = now or datetime.now(UTC)
    to = data.to_status
    if to not in TRANSITIONS[job.status]:
        raise ServiceError(f"invalid_transition:{job.status}->{to}", 409)

    if to == "cancelled":
        if not data.cancelled_reason:
            raise ServiceError("cancelled_reason_required")
        job.cancelled_reason = data.cancelled_reason
    elif to == "ready":
        job.ready_at = now
    elif to == "in_progress" and job.status == "ready":
        job.ready_at = None  # rework
    if data.work_done is not None:
        job.work_done = data.work_done

    if to == "delivered":
        from app.services import job_card_service

        bill = await job_card_service.bill_for_delivery(session, job, data.final_amount)
        if bill is None:
            raise ServiceError("final_amount_required")
        paid = data.amount_paid if data.amount_paid is not None else bill
        if paid > bill:
            raise ServiceError("paid_exceeds_bill")
        if data.next_service_due_on is not None and data.next_service_due_on <= today_ist(now):
            raise ServiceError("next_service_must_be_future")
        if data.hour_meter is not None:
            if job.hour_meter is not None and data.hour_meter < job.hour_meter:
                raise ServiceError("hour_meter_went_back")
            job.hour_meter = data.hour_meter
        due_on = data.next_service_due_on
        if data.next_service_due_hours is not None:
            if job.hour_meter is None:
                raise ServiceError("hour_meter_required")
            if data.next_service_due_hours <= job.hour_meter:
                raise ServiceError("next_hours_must_exceed_meter")
            job.next_service_due_hours = data.next_service_due_hours
            due_on = due_on or job_card_service.estimate_due_on(
                job.hour_meter, data.next_service_due_hours, today_ist(now)
            )
        job.final_amount = bill
        job.amount_paid = paid
        job.delivered_at = now
        job.next_service_due_on = due_on
        job.status = to
        await session.flush()
        await _after_delivery(session, job, actor_id, now)
    else:
        job.status = to
    await session.flush()
    return job


async def _after_delivery(
    session: AsyncSession, job: ServiceJob, actor_id: UUID, now: datetime
) -> None:
    from app.services import dues_service  # cycle: dues_service uses the helpers above

    balance = Decimal(job.final_amount) - Decimal(job.amount_paid)
    if balance > 0:
        await dues_service.create_due_row(
            session,
            dealer_id=job.dealer_id,
            customer_id=job.customer_id,
            kind="service_bill",
            amount=balance,
            due_on=today_ist(now) + timedelta(days=7),
            description=f"Job #{job.job_no} · {job.tractor_model}",
            assigned_user_id=None,
            created_by=actor_id,
            service_job_id=job.id,
            now=now,
        )
    if job.next_service_due_on is not None:
        session.add(
            Task(
                dealer_id=job.dealer_id,
                service_job_id=job.id,
                user_id=job.assigned_user_id or actor_id,
                due_at=at_work_hour(
                    job.next_service_due_on - timedelta(days=REMIND_DAYS_BEFORE), now
                ),
                type="service_reminder",
            )
        )


async def linked_due_id(session: AsyncSession, job_id: UUID) -> UUID | None:
    return await session.scalar(select(CustomerDue.id).where(CustomerDue.service_job_id == job_id))


# ---------------- reminder task outcomes ----------------


async def apply_outcome(
    session: AsyncSession,
    *,
    task: Task,
    outcome: str,
    next_action_at: datetime | None,
    now: datetime,
) -> None:
    job = await session.get(ServiceJob, task.service_job_id)
    if job is None:
        return
    if outcome == "not_picked":
        session.add(
            Task(
                dealer_id=task.dealer_id,
                service_job_id=job.id,
                user_id=task.user_id,
                due_at=next_action_at or now + timedelta(days=1),
                type="service_reminder",
            )
        )
    elif outcome == "sold_tractor":
        job.next_service_due_on = None
    # booked / not_needed: done; booking opens a new job card from the UI


def suggest(outcome: str, now: datetime) -> datetime | None:
    return now + timedelta(days=1) if outcome == "not_picked" else None


# ---------------- customer WhatsApp reminders (daily sweep) ----------------


def reminder_vars(customer: Customer, job: ServiceJob, dealer: Dealer) -> dict[str, str]:
    return {
        "1": customer.name,
        "2": job.tractor_model[:60],
        "3": job.next_service_due_on.strftime("%d %b"),
        "4": dealer.name[:60],
    }


async def send_service_reminders(now: datetime | None = None) -> dict:
    """Customers whose next service is within REMIND_DAYS_BEFORE days get one
    WhatsApp template, only with WhatsApp consent and not opted out. Every
    due job is marked processed so a no-consent customer is not re-checked daily."""
    now = now or datetime.now(UTC)
    horizon = today_ist(now) + timedelta(days=REMIND_DAYS_BEFORE)
    sent = no_consent = 0
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        rows = (
            await s.execute(
                select(ServiceJob, Customer, Dealer)
                .join(Customer, Customer.id == ServiceJob.customer_id)
                .join(Dealer, Dealer.id == ServiceJob.dealer_id)
                .where(
                    ServiceJob.status == "delivered",
                    ServiceJob.next_service_due_on.is_not(None),
                    ServiceJob.next_service_due_on <= horizon,
                    ServiceJob.reminder_sent_at.is_(None),
                    Dealer.status == "active",
                )
                .with_for_update(of=ServiceJob, skip_locked=True)
            )
        ).all()
        for job, customer, dealer in rows:
            job.reminder_sent_at = now
            if not customer.consent_whatsapp or customer.opted_out_at is not None:
                no_consent += 1
                continue
            await outbox_service.enqueue(
                s,
                dealer_id=dealer.id,
                customer_id=customer.id,
                kind="wa_template",
                payload={
                    "template_name": REMINDER_TEMPLATE,
                    "template_vars": {
                        **reminder_vars(customer, job, dealer),
                        "language": customer.language,
                    },
                    "from_phone": dealer.whatsapp_number or "",
                },
                idempotency_key=f"svc-reminder:{job.id}:{job.next_service_due_on.isoformat()}",
            )
            sent += 1
    return {"status": "done", "queued": sent, "no_consent": no_consent}


# ---------------- share job card via WhatsApp ----------------

JOB_CARD_TEMPLATE = "job_card_summary_v1"

_JOB_BODY = {
    "en": (
        "{dealer}\nJob #{job_no} · {tractor}\n"
        "{complaint}\n{work}\n"
        "Bill: {bill} | Paid: {paid}{balance}\n{next}"
    ),
    "hi": (
        "{dealer}\nजॉब #{job_no} · {tractor}\n"
        "{complaint}\n{work}\n"
        "बिल: {bill} | भुगतान: {paid}{balance}\n{next}"
    ),
    "mr": (
        "{dealer}\nजॉब #{job_no} · {tractor}\n"
        "{complaint}\n{work}\n"
        "बिल: {bill} | भरले: {paid}{balance}\n{next}"
    ),
}

_BAL = {"en": " | Due: {bal}", "hi": " | बकाया: {bal}", "mr": " | बाकी: {bal}"}
_NEXT = {
    "en": "Next service: {date}",
    "hi": "अगली सर्विस: {date}",
    "mr": "पुढील सर्व्हिस: {date}",
}
_WORK_LABEL = {"en": "Work: ", "hi": "काम: ", "mr": "काम: "}


def _fmt_inr(v) -> str:
    from decimal import Decimal

    from app.services.stock_match_service import fmt_inr as _fi

    return _fi(Decimal(v)) if v is not None else "—"


def _job_body(job: ServiceJob, customer: Customer, dealer: Dealer, lang: str) -> str:
    lang = lang if lang in _JOB_BODY else "en"
    bill = job.final_amount or job.estimate_amount
    paid = job.amount_paid or 0
    bal = (bill - paid) if bill is not None and paid is not None else None
    work = (_WORK_LABEL[lang] + (job.work_done or "—"))[:200]
    balance = _BAL[lang].format(bal=_fmt_inr(bal)) if bal and bal > 0 else ""
    nxt = (
        _NEXT[lang].format(date=job.next_service_due_on.strftime("%d %b"))
        if job.next_service_due_on
        else ""
    )
    return (
        _JOB_BODY[lang]
        .format(
            dealer=dealer.name,
            job_no=job.job_no,
            tractor=job.tractor_model,
            complaint=job.complaint[:100],
            work=work,
            bill=_fmt_inr(bill),
            paid=_fmt_inr(paid),
            balance=balance,
            next=nxt,
        )
        .strip()
    )


async def share_job_card(
    session: AsyncSession,
    *,
    job: ServiceJob,
    user_id: UUID,
    client_key: str,
) -> OutboxItem:
    if job.status == "cancelled":
        raise ServiceError("job_cancelled", 409)
    customer = await session.get(Customer, job.customer_id)
    if customer is None:
        raise ServiceError("customer_not_found", 404)
    if customer.opted_out_at is not None:
        raise ServiceError("opted_out", 409)

    key = f"jobshare:{job.id}:{client_key}"
    existing = await session.scalar(select(OutboxItem).where(OutboxItem.idempotency_key == key))
    if existing is not None:
        return existing

    dealer = await session.get(Dealer, job.dealer_id)
    conv = await session.scalar(
        select(Conversation).where(
            Conversation.customer_id == customer.id, Conversation.channel == "whatsapp"
        )
    )
    now = datetime.now(UTC)
    closes = (
        conv.last_customer_message_at + timedelta(hours=settings.whatsapp_session_window_hours)
        if conv and conv.last_customer_message_at
        else None
    )
    in_window = closes is not None and closes > now

    if not in_window and not customer.consent_whatsapp:
        raise ServiceError("no_whatsapp_consent", 409)

    lang = customer.language if customer.language in _JOB_BODY else "en"
    base = {"from_phone": dealer.whatsapp_number or "", "to_phone": customer.phone}

    if in_window:
        kind = "wa_session"
        payload = {**base, "body": _job_body(job, customer, dealer, lang)}
    else:
        kind = "wa_template"
        payload = {
            **base,
            "template_name": JOB_CARD_TEMPLATE,
            "language": lang,
            "template_vars": {
                "1": customer.name,
                "2": f"#{job.job_no} {job.tractor_model}"[:60],
                "3": _fmt_inr(job.final_amount or job.estimate_amount),
                "4": dealer.name[:60],
            },
        }
    return await outbox_service.enqueue(
        session,
        dealer_id=job.dealer_id,
        customer_id=customer.id,
        kind=kind,
        payload=payload,
        idempotency_key=key,
    )
