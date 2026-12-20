"""Customer support cases: farmer web chat + dealer inbox handoff (AGT-09/10).

Farmer endpoints run with a platform session (dealer-scoped tables such as customers,
service_jobs and parts_inventory have no farmer RLS policy) and authorise every request
against the signed-in account's own phone: a farmer can only touch customers, jobs,
parts and cases that belong to that phone, and `dealer_id` always comes from the
resolved customer row, never from the request. Dealer endpoints run in the tenant
session so RLS enforces the dealer boundary as well.

Adapted from the Pipecat customer-support prototype (lookup by phone, own service jobs,
parts availability without prices, ticket logging) but built on the current customer,
service, parts and inbox services instead of the voice branch.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import (
    Account,
    Customer,
    Dealer,
    PartsInventory,
    ServiceJob,
    SupportCase,
    SupportCaseEvent,
    User,
)
from app.schemas.support import SupportCaseCreateIn
from app.services import support_triage

OPEN_STATUSES = ("open", "in_progress", "waiting_customer")
CLOSED_STATUSES = ("resolved", "closed")
SUPPORT_ROLES = ("owner", "sales", "service")

_TRANSITIONS: dict[str, set[str]] = {
    "open": {"in_progress", "waiting_customer", "resolved", "closed"},
    "in_progress": {"open", "waiting_customer", "resolved", "closed"},
    "waiting_customer": {"open", "in_progress", "resolved", "closed"},
    "resolved": {"closed", "open"},
    "closed": {"open"},
}


class SupportError(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


# ---------------- shared helpers ----------------


def _now() -> datetime:
    return datetime.now(UTC)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _add_event(
    session: AsyncSession,
    case: SupportCase,
    type: str,
    actor_type: str,
    *,
    actor_id: UUID | None = None,
    body: str | None = None,
    payload: dict | None = None,
    idempotency_key: str | None = None,
    now: datetime | None = None,
) -> SupportCaseEvent:
    event = SupportCaseEvent(
        dealer_id=case.dealer_id,
        case_id=case.id,
        type=type,
        body=body,
        payload=payload,
        actor_type=actor_type,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
        created_at=now or _now(),
    )
    session.add(event)
    return event


def _event_dict(e: SupportCaseEvent) -> dict:
    return {
        "id": e.id,
        "type": e.type,
        "body": e.body,
        "payload": e.payload,
        "actor_type": e.actor_type,
        "actor_id": e.actor_id,
        "created_at": e.created_at,
    }


def _case_dict(
    case: SupportCase,
    *,
    dealer_name: str | None = None,
    assigned_name: str | None = None,
    events: list[SupportCaseEvent] | None = None,
) -> dict:
    return {
        "id": case.id,
        "case_no": case.case_no,
        "dealer_id": case.dealer_id,
        "dealer_name": dealer_name,
        "customer_id": case.customer_id,
        "category": case.category,
        "status": case.status,
        "priority": case.priority,
        "subject": case.subject,
        "description": case.description,
        "language": case.language,
        "service_job_id": case.service_job_id,
        "part_query": case.part_query,
        "needs_human": case.needs_human,
        "assigned_user_id": case.assigned_user_id,
        "assigned_name": assigned_name,
        "acknowledged_at": case.acknowledged_at,
        "first_response_at": case.first_response_at,
        "resolved_at": case.resolved_at,
        "closed_at": case.closed_at,
        "created_at": case.created_at,
        "updated_at": case.updated_at,
        "events": [_event_dict(e) for e in (events or [])],
    }


def _job_dict(job: ServiceJob) -> dict:
    return {
        "id": job.id,
        "job_no": job.job_no,
        "job_type": job.job_type,
        "status": job.status,
        "tractor_model": job.tractor_model,
        "registration_no": job.registration_no,
        "complaint": job.complaint,
        "work_done": job.work_done,
        "promised_at": job.promised_at,
        "ready_at": job.ready_at,
        "created_at": job.created_at,
    }


# ---------------- farmer side ----------------


async def _account(session: AsyncSession, account_id: UUID) -> Account:
    account = await session.get(Account, account_id)
    if account is None:
        raise SupportError(404, "not_found")
    return account


async def _own_customer(session: AsyncSession, account_id: UUID, customer_id: UUID) -> Customer:
    account = await _account(session, account_id)
    customer = await session.scalar(
        select(Customer).where(Customer.id == customer_id, Customer.phone == account.phone)
    )
    if customer is None:
        raise SupportError(404, "not_found")
    return customer


async def _own_case(
    session: AsyncSession, account_id: UUID, case_id: UUID
) -> tuple[SupportCase, Customer]:
    account = await _account(session, account_id)
    row = (
        await session.execute(
            select(SupportCase, Customer)
            .join(Customer, Customer.id == SupportCase.customer_id)
            .where(SupportCase.id == case_id, Customer.phone == account.phone)
        )
    ).first()
    if row is None:
        raise SupportError(404, "not_found")
    return row[0], row[1]


async def _next_case_no(session: AsyncSession, dealer_id: UUID) -> int:
    current = await session.scalar(
        select(func.coalesce(func.max(SupportCase.case_no), 0)).where(
            SupportCase.dealer_id == dealer_id
        )
    )
    return int(current or 0) + 1


async def list_my_dealers(session: AsyncSession, account_id: UUID) -> list[dict]:
    account = await _account(session, account_id)
    rows = (
        await session.execute(
            select(Customer, Dealer)
            .join(Dealer, Dealer.id == Customer.dealer_id)
            .where(Customer.phone == account.phone)
            .order_by(Dealer.name, Customer.created_at)
        )
    ).all()
    return [
        {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "customer_id": customer.id,
            "language": customer.language,
            "city": dealer.city,
            "state": dealer.state,
        }
        for customer, dealer in rows
    ]


async def create_case(
    session: AsyncSession, *, account_id: UUID, data: SupportCaseCreateIn
) -> tuple[SupportCase, str]:
    customer = await _own_customer(session, account_id, data.customer_id)
    key = f"farmer:{customer.id}:{data.client_key}" if data.client_key else None
    if key:
        existing = await session.scalar(
            select(SupportCase).where(
                SupportCase.dealer_id == customer.dealer_id,
                SupportCase.idempotency_key == key,
            )
        )
        if existing is not None:
            return existing, support_triage.acknowledgement(existing.case_no, existing.language)

    if data.service_job_id is not None:
        job = await session.scalar(
            select(ServiceJob).where(
                ServiceJob.id == data.service_job_id,
                ServiceJob.customer_id == customer.id,
                ServiceJob.dealer_id == customer.dealer_id,
            )
        )
        if job is None:
            raise SupportError(422, "service_job_not_found")

    result = support_triage.triage(data.description, category=data.category, subject=data.subject)
    now = _now()
    case: SupportCase | None = None
    for _ in range(3):
        try:
            async with session.begin_nested():
                case = SupportCase(
                    dealer_id=customer.dealer_id,
                    customer_id=customer.id,
                    case_no=await _next_case_no(session, customer.dealer_id),
                    channel="web",
                    category=result.category,
                    status="open",
                    priority=result.priority,
                    subject=data.subject.strip(),
                    description=data.description.strip(),
                    language=data.language,
                    service_job_id=data.service_job_id,
                    part_query=(data.part_query or "").strip() or None,
                    needs_human=result.needs_human,
                    idempotency_key=key,
                    acknowledged_at=now,
                )
                session.add(case)
                await session.flush()
            break
        except IntegrityError:
            case = None
            if key:
                existing = await session.scalar(
                    select(SupportCase).where(
                        SupportCase.dealer_id == customer.dealer_id,
                        SupportCase.idempotency_key == key,
                    )
                )
                if existing is not None:
                    return existing, support_triage.acknowledgement(
                        existing.case_no, existing.language
                    )
            continue
    if case is None:
        raise SupportError(409, "case_no_conflict")

    ack = support_triage.acknowledgement(case.case_no, case.language)
    _add_event(
        session,
        case,
        "created",
        "customer",
        body=case.description,
        payload={"category": case.category, "priority": case.priority, "channel": "web"},
        now=now,
    )
    # Distinct timestamp so timeline order is deterministic when both happen in one tx.
    _add_event(
        session,
        case,
        "acknowledged",
        "system",
        body=ack,
        now=now + timedelta(microseconds=1),
    )
    await session.flush()
    return case, ack


async def list_my_cases(
    session: AsyncSession, account_id: UUID, *, customer_id: UUID | None = None, limit: int = 50
) -> list[dict]:
    account = await _account(session, account_id)
    q = (
        select(SupportCase, Dealer.name)
        .join(Customer, Customer.id == SupportCase.customer_id)
        .join(Dealer, Dealer.id == SupportCase.dealer_id)
        .where(Customer.phone == account.phone)
    )
    if customer_id is not None:
        q = q.where(SupportCase.customer_id == customer_id)
    rows = (await session.execute(q.order_by(SupportCase.created_at.desc()).limit(limit))).all()
    return [_case_dict(case, dealer_name=dealer_name) for case, dealer_name in rows]


async def get_my_case(session: AsyncSession, account_id: UUID, case_id: UUID) -> dict:
    case, _customer = await _own_case(session, account_id, case_id)
    dealer_name = await session.scalar(select(Dealer.name).where(Dealer.id == case.dealer_id))
    events = list(
        (
            await session.scalars(
                select(SupportCaseEvent)
                .where(SupportCaseEvent.case_id == case.id)
                .order_by(SupportCaseEvent.created_at, SupportCaseEvent.id)
            )
        ).all()
    )
    return _case_dict(case, dealer_name=dealer_name, events=events)


async def add_my_message(
    session: AsyncSession, *, account_id: UUID, case_id: UUID, body: str
) -> dict:
    case, _customer = await _own_case(session, account_id, case_id)
    now = _now()
    reopened = case.status in CLOSED_STATUSES
    if reopened:
        case.status = "open"
        case.resolved_at = None
        case.closed_at = None
    case.needs_human = True
    case.updated_at = now
    event = _add_event(session, case, "customer_message", "customer", body=body.strip(), now=now)
    await session.flush()
    return _event_dict(event)


async def my_service_jobs(
    session: AsyncSession, *, account_id: UUID, customer_id: UUID, limit: int = 20
) -> list[dict]:
    customer = await _own_customer(session, account_id, customer_id)
    jobs = (
        await session.scalars(
            select(ServiceJob)
            .where(
                ServiceJob.customer_id == customer.id,
                ServiceJob.dealer_id == customer.dealer_id,
            )
            .order_by(ServiceJob.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [_job_dict(j) for j in jobs]


async def search_parts(
    session: AsyncSession, *, account_id: UUID, customer_id: UUID, q: str | None, limit: int = 20
) -> list[dict]:
    """Parts availability for the farmer's own dealer. Prices are never returned."""
    customer = await _own_customer(session, account_id, customer_id)
    query = select(PartsInventory).where(PartsInventory.dealer_id == customer.dealer_id)
    if q and q.strip():
        like = f"%{_escape_like(q.strip())}%"
        query = query.where(
            PartsInventory.part_no.ilike(like, escape="\\")
            | PartsInventory.description.ilike(like, escape="\\")
        )
    parts = (await session.scalars(query.order_by(PartsInventory.description).limit(limit))).all()
    out = []
    for p in parts:
        if p.qty_on_hand <= 0:
            availability = "out_of_stock"
        elif p.qty_on_hand <= p.min_qty:
            availability = "low_stock"
        else:
            availability = "in_stock"
        out.append(
            {
                "part_no": p.part_no,
                "description": p.description,
                "availability": availability,
                "in_stock": p.qty_on_hand > 0,
            }
        )
    return out


# ---------------- dealer side ----------------


async def list_cases(
    session: AsyncSession,
    *,
    view: str,
    status: str | None,
    category: str | None,
    user_id: UUID | None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    assignee = aliased(User)
    q = (
        select(SupportCase, Customer, assignee.name)
        .join(Customer, Customer.id == SupportCase.customer_id)
        .outerjoin(assignee, assignee.id == SupportCase.assigned_user_id)
    )
    if status:
        q = q.where(SupportCase.status == status)
    elif view == "open":
        q = q.where(SupportCase.status.in_(OPEN_STATUSES))
    elif view == "unassigned":
        q = q.where(SupportCase.status.in_(OPEN_STATUSES), SupportCase.assigned_user_id.is_(None))
    elif view == "mine":
        q = q.where(SupportCase.status.in_(OPEN_STATUSES), SupportCase.assigned_user_id == user_id)
    if category:
        q = q.where(SupportCase.category == category)
    rows = (
        await session.execute(q.order_by(SupportCase.created_at.desc()).offset(offset).limit(limit))
    ).all()
    if not rows:
        return []
    case_ids = [case.id for case, _c, _a in rows]
    last_events: dict[UUID, SupportCaseEvent] = {}
    for e in (
        await session.scalars(
            select(SupportCaseEvent)
            .where(SupportCaseEvent.case_id.in_(case_ids))
            .order_by(SupportCaseEvent.created_at.desc())
        )
    ).all():
        last_events.setdefault(e.case_id, e)
    out = []
    for case, customer, assigned_name in rows:
        last = last_events.get(case.id)
        out.append(
            {
                "id": case.id,
                "case_no": case.case_no,
                "customer_id": customer.id,
                "customer_name": customer.name,
                "customer_phone": customer.phone,
                "category": case.category,
                "status": case.status,
                "priority": case.priority,
                "subject": case.subject,
                "language": case.language,
                "service_job_id": case.service_job_id,
                "needs_human": case.needs_human,
                "assigned_user_id": case.assigned_user_id,
                "assigned_name": assigned_name,
                "last_event_type": last.type if last else None,
                "last_event_at": last.created_at if last else None,
                "created_at": case.created_at,
                "updated_at": case.updated_at,
            }
        )
    return out


async def get_case(session: AsyncSession, case_id: UUID) -> dict:
    assignee = aliased(User)
    row = (
        await session.execute(
            select(SupportCase, Customer, assignee.name)
            .join(Customer, Customer.id == SupportCase.customer_id)
            .outerjoin(assignee, assignee.id == SupportCase.assigned_user_id)
            .where(SupportCase.id == case_id)
        )
    ).first()
    if row is None:
        raise SupportError(404, "not_found")
    case, customer, assigned_name = row
    events = list(
        (
            await session.scalars(
                select(SupportCaseEvent)
                .where(SupportCaseEvent.case_id == case.id)
                .order_by(SupportCaseEvent.created_at, SupportCaseEvent.id)
            )
        ).all()
    )
    job = (
        await session.get(ServiceJob, case.service_job_id)
        if case.service_job_id is not None
        else None
    )
    out = _case_dict(case, assigned_name=assigned_name, events=events)
    out.update(
        {
            "customer_name": customer.name,
            "customer_phone": customer.phone,
            "customer_language": customer.language,
            "opted_out": customer.opted_out_at is not None,
            "service_job": _job_dict(job) if job is not None else None,
        }
    )
    return out


async def _case_or_404(session: AsyncSession, case_id: UUID) -> SupportCase:
    case = await session.get(SupportCase, case_id)
    if case is None:
        raise SupportError(404, "not_found")
    return case


async def take_over(session: AsyncSession, case_id: UUID, *, user_id: UUID) -> SupportCase:
    case = await _case_or_404(session, case_id)
    now = _now()
    if case.assigned_user_id != user_id:
        case.assigned_user_id = user_id
        _add_event(session, case, "taken_over", "staff", actor_id=user_id, payload={}, now=now)
    if case.status == "open":
        case.status = "in_progress"
    case.needs_human = False
    case.updated_at = now
    await session.flush()
    return case


async def assign(
    session: AsyncSession, case_id: UUID, *, assignee_id: UUID, actor_id: UUID
) -> SupportCase:
    case = await _case_or_404(session, case_id)
    assignee = await session.get(User, assignee_id)
    if assignee is None or not assignee.active or assignee.dealer_id != case.dealer_id:
        raise SupportError(404, "user_not_found")
    if assignee.role not in SUPPORT_ROLES:
        raise SupportError(422, "user_not_in_support_role")
    now = _now()
    case.assigned_user_id = assignee_id
    if case.status == "open":
        case.status = "in_progress"
    case.needs_human = False
    case.updated_at = now
    _add_event(
        session,
        case,
        "assigned",
        "staff",
        actor_id=actor_id,
        payload={"assigned_to": str(assignee_id)},
        now=now,
    )
    await session.flush()
    return case


async def reply(
    session: AsyncSession, case_id: UUID, *, user_id: UUID, body: str, client_key: str
) -> tuple[SupportCaseEvent, SupportCase]:
    key = f"staff:{user_id}:{client_key}"
    existing = await session.scalar(
        select(SupportCaseEvent).where(
            SupportCaseEvent.case_id == case_id, SupportCaseEvent.idempotency_key == key
        )
    )
    case = await _case_or_404(session, case_id)
    if existing is not None:
        return existing, case
    now = _now()
    if case.status in CLOSED_STATUSES:
        case.status = "in_progress"
        case.resolved_at = None
        case.closed_at = None
    elif case.status == "open":
        case.status = "in_progress"
    if case.assigned_user_id is None:
        case.assigned_user_id = user_id
    if case.first_response_at is None:
        case.first_response_at = now
    case.needs_human = False
    case.updated_at = now
    event = _add_event(
        session,
        case,
        "staff_reply",
        "staff",
        actor_id=user_id,
        body=body.strip(),
        idempotency_key=key,
        now=now,
    )
    await session.flush()
    return event, case


async def set_status(
    session: AsyncSession, case_id: UUID, *, user_id: UUID, status: str
) -> SupportCase:
    case = await _case_or_404(session, case_id)
    previous = case.status
    if status == previous:
        return case
    if status not in _TRANSITIONS.get(previous, set()):
        raise SupportError(409, "invalid_transition")
    now = _now()
    reopened = previous in CLOSED_STATUSES and status not in CLOSED_STATUSES
    case.status = status
    case.updated_at = now
    if status == "resolved":
        case.resolved_at = now
        case.closed_at = None
        case.needs_human = False
    elif status == "closed":
        case.closed_at = now
        case.resolved_at = case.resolved_at or now
        case.needs_human = False
    elif status == "waiting_customer":
        case.resolved_at = None
        case.closed_at = None
        case.needs_human = False
    elif status == "open":
        case.resolved_at = None
        case.closed_at = None
        case.needs_human = True
    else:  # in_progress
        case.resolved_at = None
        case.closed_at = None
        case.needs_human = False
    event_type = (
        "resolved" if status == "resolved" else ("reopened" if reopened else "status_changed")
    )
    _add_event(
        session,
        case,
        event_type,
        "staff",
        actor_id=user_id,
        payload={"from": previous, "to": status},
        now=now,
    )
    await session.flush()
    return case


async def summary(session: AsyncSession) -> dict:
    open_q = (
        select(func.count()).select_from(SupportCase).where(SupportCase.status.in_(OPEN_STATUSES))
    )
    open_count = await session.scalar(open_q) or 0
    unassigned = await session.scalar(open_q.where(SupportCase.assigned_user_id.is_(None))) or 0
    urgent = await session.scalar(open_q.where(SupportCase.priority == "urgent")) or 0
    needs_human = await session.scalar(open_q.where(SupportCase.needs_human.is_(True))) or 0
    return {
        "open": int(open_count),
        "unassigned": int(unassigned),
        "urgent": int(urgent),
        "needs_human": int(needs_human),
    }
