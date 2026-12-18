"""Workshop job cards (owner + service staff) and dues ledger (owner + recovery staff)."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.models import Customer, CustomerDue, Dealer, DuePayment, ServiceJob, User
from app.schemas.service import (
    DueCreateIn,
    DueDetailOut,
    DueOut,
    DuesSummaryOut,
    DueUpdateIn,
    JobCardOut,
    JobCreateIn,
    JobLineIn,
    JobLineOut,
    JobLineUpdateIn,
    JobOut,
    JobShareIn,
    JobShareOut,
    JobTotalsOut,
    JobTransitionIn,
    JobUpdateIn,
    PartSuggestOut,
    PaymentIn,
    PaymentOut,
    WriteOffIn,
)
from app.services import audit_service, dues_service, job_card_service, service_job_service
from app.services.service_job_service import ServiceError, today_ist

jobs_router = APIRouter(prefix="/v1/service/jobs", tags=["service"])
dues_router = APIRouter(prefix="/v1/dues", tags=["dues"])

workshop = require_role("owner", "service")
recovery = require_role("owner", "recovery")
owner_only = require_role("owner")


def _raise(e: ServiceError):
    raise HTTPException(e.status, e.code) from None


def _ids(principal: dict) -> tuple[UUID, UUID]:
    return UUID(principal["dealer_id"]), UUID(principal["user_id"])


# ======================= jobs =======================

Assignee = aliased(User)


def _job_query():
    return (
        select(ServiceJob, Customer, Assignee.name)
        .join(Customer, Customer.id == ServiceJob.customer_id)
        .outerjoin(Assignee, Assignee.id == ServiceJob.assigned_user_id)
    )


async def _job_out(session: AsyncSession, row) -> JobOut:
    job, cust, assigned_name = row
    return JobOut(
        id=job.id,
        job_no=job.job_no,
        job_type=job.job_type,
        status=job.status,
        customer_id=cust.id,
        customer_name=cust.name,
        customer_phone=cust.phone,
        tractor_model=job.tractor_model,
        registration_no=job.registration_no,
        hour_meter=job.hour_meter,
        complaint=job.complaint,
        work_done=job.work_done,
        assigned_user_id=job.assigned_user_id,
        assigned_name=assigned_name,
        promised_at=job.promised_at,
        estimate_amount=job.estimate_amount,
        final_amount=job.final_amount,
        amount_paid=job.amount_paid,
        ready_at=job.ready_at,
        delivered_at=job.delivered_at,
        cancelled_reason=job.cancelled_reason,
        next_service_due_on=job.next_service_due_on,
        next_service_due_hours=job.next_service_due_hours,
        discount_amount=job.discount_amount,
        due_id=await service_job_service.linked_due_id(session, job.id),
        created_at=job.created_at,
    )


async def _load_job(session: AsyncSession, job_id: UUID) -> JobOut:
    row = (await session.execute(_job_query().where(ServiceJob.id == job_id))).first()
    if row is None:
        raise HTTPException(404, "not_found")
    out = await _job_out(session, row)
    lines = await job_card_service.lines_for(session, job_id)
    t = job_card_service.totals(lines, row[0].discount_amount)
    out.lines = [
        JobLineOut(
            id=ln.id,
            kind=ln.kind,
            description=ln.description,
            part_no=ln.part_no,
            qty=ln.qty,
            unit_price=ln.unit_price,
            amount=job_card_service.line_amount(ln),
        )
        for ln in lines
    ]
    out.totals = JobTotalsOut(**t.__dict__) if lines else None
    return out


async def _get_job(session: AsyncSession, job_id: UUID) -> ServiceJob:
    job = await session.get(ServiceJob, job_id)  # RLS: own dealer only
    if job is None:
        raise HTTPException(404, "not_found")
    return job


@jobs_router.post("", response_model=JobOut, status_code=201)
async def create_job(
    body: JobCreateIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    dealer_id, user_id = _ids(principal)
    try:
        job = await service_job_service.create_job(
            session, dealer_id=dealer_id, actor_id=user_id, data=body
        )
    except ServiceError as e:
        _raise(e)
    return await _load_job(session, job.id)


@jobs_router.get("", response_model=list[JobOut])
async def list_jobs(
    view: Literal["active", "delivered", "cancelled", "all"] = "active",
    customer_id: UUID | None = None,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[JobOut]:
    q = _job_query()
    if view == "active":
        q = q.where(ServiceJob.status.in_(service_job_service.ACTIVE)).order_by(
            ServiceJob.promised_at.asc().nulls_last(), ServiceJob.job_no
        )
    else:
        if view != "all":
            q = q.where(ServiceJob.status == view)
        q = q.order_by(ServiceJob.job_no.desc())
    if customer_id is not None:
        q = q.where(ServiceJob.customer_id == customer_id)
    rows = (await session.execute(q.limit(200))).all()
    return [await _job_out(session, r) for r in rows]


@jobs_router.get("/parts", response_model=list[PartSuggestOut])
async def suggest_parts(
    q: str | None = Query(None, max_length=60),
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[dict]:
    return await job_card_service.suggest_parts(session, q)


@jobs_router.get("/{job_id}", response_model=JobOut)
async def get_job(
    job_id: UUID,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    return await _load_job(session, job_id)


@jobs_router.patch("/{job_id}", response_model=JobOut)
async def update_job(
    job_id: UUID,
    body: JobUpdateIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    job = await _get_job(session, job_id)
    before = job.discount_amount
    try:
        await service_job_service.update_job(session, job, body)
    except ServiceError as e:
        _raise(e)
    ch = audit_service.diff({"discount": before}, {"discount": job.discount_amount})
    if ch:
        await audit_service.record(
            session,
            principal=principal,
            action="job.discount",
            entity_type="service_job",
            entity_id=job.id,
            entity_label=f"#{job.job_no} {job.tractor_model}",
            changes=ch,
        )
    return await _load_job(session, job.id)


@jobs_router.post("/{job_id}/lines", response_model=JobOut, status_code=201)
async def add_line(
    job_id: UUID,
    body: JobLineIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    job = await _get_job(session, job_id)
    try:
        await job_card_service.add_line(
            session, job, data=body, actor_id=UUID(principal["user_id"])
        )
    except ServiceError as e:
        _raise(e)
    return await _load_job(session, job.id)


@jobs_router.patch("/{job_id}/lines/{line_id}", response_model=JobOut)
async def update_line(
    job_id: UUID,
    line_id: UUID,
    body: JobLineUpdateIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    job = await _get_job(session, job_id)
    try:
        await job_card_service.update_line(session, job, line_id, body)
    except ServiceError as e:
        _raise(e)
    return await _load_job(session, job.id)


@jobs_router.delete("/{job_id}/lines/{line_id}", response_model=JobOut)
async def delete_line(
    job_id: UUID,
    line_id: UUID,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    job = await _get_job(session, job_id)
    try:
        await job_card_service.delete_line(session, job, line_id)
    except ServiceError as e:
        _raise(e)
    return await _load_job(session, job.id)


@jobs_router.get("/{job_id}/card", response_model=JobCardOut)
async def job_card(
    job_id: UUID,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobCardOut:
    out = await _load_job(session, job_id)
    dealer = await session.get(Dealer, UUID(principal["dealer_id"]))
    return JobCardOut(
        dealer_name=dealer.name,
        dealer_city=dealer.city,
        dealer_phone=dealer.whatsapp_number,
        job=out,
        printed_at=datetime.now(UTC),
    )


@jobs_router.get("/{job_id}/card.pdf")
async def job_card_pdf(
    job_id: UUID,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
):
    from fastapi.responses import Response

    from app.services import job_card_pdf as pdf_svc

    out = await _load_job(session, job_id)
    dealer = await session.get(Dealer, UUID(principal["dealer_id"]))
    tot = out.totals
    data = pdf_svc.generate(
        dealer_name=dealer.name,
        dealer_city=dealer.city,
        dealer_phone=dealer.whatsapp_number,
        job_no=out.job_no,
        job_type=out.job_type,
        customer_name=out.customer_name,
        customer_phone=out.customer_phone,
        tractor_model=out.tractor_model,
        registration_no=out.registration_no,
        hour_meter=out.hour_meter,
        complaint=out.complaint,
        work_done=out.work_done,
        lines=[ln.model_dump() for ln in (out.lines or [])],
        subtotal=tot.subtotal if tot else None,
        discount=tot.discount if tot else None,
        total=tot.total if tot else None,
        final_amount=out.final_amount,
        estimate_amount=out.estimate_amount,
        amount_paid=out.amount_paid,
        next_service_due_on=out.next_service_due_on,
        next_service_due_hours=out.next_service_due_hours,
        created_at=str(out.created_at),
        delivered_at=str(out.delivered_at) if out.delivered_at else None,
    )
    fname = f"job-card-{out.job_no}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@jobs_router.post("/{job_id}/transition", response_model=JobOut)
async def transition_job(
    job_id: UUID,
    body: JobTransitionIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobOut:
    _, user_id = _ids(principal)
    job = await _get_job(session, job_id)
    try:
        await service_job_service.transition(session, job=job, actor_id=user_id, data=body)
    except ServiceError as e:
        _raise(e)
    return await _load_job(session, job.id)


@jobs_router.post("/{job_id}/share", response_model=JobShareOut, status_code=201)
async def share_job(
    job_id: UUID,
    body: JobShareIn,
    principal: dict = Depends(workshop),
    session: AsyncSession = Depends(get_session_tenant),
) -> JobShareOut:
    job = await _get_job(session, job_id)
    try:
        row = await service_job_service.share_job_card(
            session,
            job=job,
            user_id=UUID(principal["user_id"]),
            client_key=body.client_key,
        )
    except ServiceError as e:
        _raise(e)
    return JobShareOut(channel=row.kind, outbox_id=row.id)


# ======================= dues =======================


def _due_query():
    return (
        select(CustomerDue, Customer, Assignee.name)
        .join(Customer, Customer.id == CustomerDue.customer_id)
        .outerjoin(Assignee, Assignee.id == CustomerDue.assigned_user_id)
    )


def _due_out(row, today) -> DueOut:
    due, cust, assigned_name = row
    return DueOut(
        id=due.id,
        customer_id=cust.id,
        customer_name=cust.name,
        customer_phone=cust.phone,
        service_job_id=due.service_job_id,
        kind=due.kind,
        description=due.description,
        amount=due.amount,
        balance=due.balance,
        due_on=due.due_on,
        days_overdue=dues_service.days_overdue(due.due_on, today) if due.status == "open" else 0,
        bucket=dues_service.bucket(due.due_on, today) if due.status == "open" else "closed",
        status=due.status,
        assigned_user_id=due.assigned_user_id,
        assigned_name=assigned_name,
        promised_on=due.promised_on,
        disputed=due.disputed,
        last_contact_at=due.last_contact_at,
        closed_at=due.closed_at,
        write_off_reason=due.write_off_reason,
        created_at=due.created_at,
    )


async def _load_due(session: AsyncSession, due_id: UUID) -> DueDetailOut:
    row = (await session.execute(_due_query().where(CustomerDue.id == due_id))).first()
    if row is None:
        raise HTTPException(404, "not_found")
    Recorder = aliased(User)
    pays = (
        await session.execute(
            select(DuePayment, Recorder.name)
            .outerjoin(Recorder, Recorder.id == DuePayment.recorded_by)
            .where(DuePayment.due_id == due_id)
            .order_by(DuePayment.received_on.desc(), DuePayment.created_at.desc())
        )
    ).all()
    base = _due_out(row, today_ist())
    return DueDetailOut(
        **base.model_dump(),
        payments=[
            PaymentOut(
                id=p.id,
                amount=p.amount,
                mode=p.mode,
                reference=p.reference,
                received_on=p.received_on,
                recorded_by_name=name,
                created_at=p.created_at,
            )
            for p, name in pays
        ],
    )


async def _get_due(session: AsyncSession, due_id: UUID) -> CustomerDue:
    due = await session.get(CustomerDue, due_id)
    if due is None:
        raise HTTPException(404, "not_found")
    return due


@dues_router.get("/summary", response_model=DuesSummaryOut)
async def dues_summary(
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
) -> DuesSummaryOut:
    dealer_id, _ = _ids(principal)
    return DuesSummaryOut(**await dues_service.summary(session, dealer_id))


@dues_router.get("/report.pdf")
async def dues_ageing_report(
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Download a PDF ageing report of all open dues."""
    from fastapi.responses import Response

    from app.services import dues_report_pdf
    from app.services.dues_service import bucket

    dealer_id, _ = _ids(principal)
    dealer = await session.get(Dealer, dealer_id)
    today = dues_service.today_ist(datetime.now(UTC))

    # Fetch open dues with customer name
    rows = (
        await session.execute(
            select(CustomerDue, Customer.name)
            .join(Customer, Customer.id == CustomerDue.customer_id)
            .where(CustomerDue.dealer_id == dealer_id, CustomerDue.status == "open")
            .order_by(CustomerDue.due_on.asc())
        )
    ).all()

    dues_list = [
        {
            "customer_name": cname,
            "kind": due.kind,
            "description": due.description,
            "amount": due.amount,
            "balance": due.balance,
            "due_on": due.due_on,
            "bucket": bucket(due.due_on, today),
        }
        for due, cname in rows
    ]

    summary = await dues_service.summary(session, dealer_id)
    data = dues_report_pdf.generate(
        dealer_name=dealer.name,
        dealer_city=dealer.city,
        today=today,
        buckets=summary["buckets"],
        dues=dues_list,
    )
    fname = f"dues-report-{today.isoformat()}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@dues_router.post("", response_model=DueDetailOut, status_code=201)
async def create_due(
    body: DueCreateIn,
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
) -> DueDetailOut:
    dealer_id, user_id = _ids(principal)
    try:
        due = await dues_service.create_due(
            session, dealer_id=dealer_id, actor_id=user_id, data=body
        )
    except ServiceError as e:
        _raise(e)
    return await _load_due(session, due.id)


@dues_router.get("", response_model=list[DueOut])
async def list_dues(
    status: Literal["open", "settled", "written_off", "all"] = "open",
    mine: bool = False,
    bucket: str | None = Query(default=None, pattern="^(not_due|0_30|31_60|61_90|90_plus)$"),
    customer_id: UUID | None = None,
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[DueOut]:
    q = _due_query()
    if status != "all":
        q = q.where(CustomerDue.status == status)
    if mine:
        q = q.where(CustomerDue.assigned_user_id == UUID(principal["user_id"]))
    if customer_id is not None:
        q = q.where(CustomerDue.customer_id == customer_id)
    q = q.order_by(CustomerDue.due_on.asc(), CustomerDue.created_at).limit(500)
    today = today_ist()
    out = [_due_out(r, today) for r in (await session.execute(q)).all()]
    if bucket is not None:
        out = [d for d in out if d.bucket == bucket]
    return out


@dues_router.get("/{due_id}", response_model=DueDetailOut)
async def get_due(
    due_id: UUID,
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
) -> DueDetailOut:
    return await _load_due(session, due_id)


@dues_router.patch("/{due_id}", response_model=DueDetailOut)
async def update_due(
    due_id: UUID,
    body: DueUpdateIn,
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
) -> DueDetailOut:
    due = await _get_due(session, due_id)
    try:
        await dues_service.update_due(session, due, body)
    except ServiceError as e:
        _raise(e)
    return await _load_due(session, due.id)


@dues_router.post("/{due_id}/payments", response_model=DueDetailOut, status_code=201)
async def record_payment(
    due_id: UUID,
    body: PaymentIn,
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
) -> DueDetailOut:
    _, user_id = _ids(principal)
    due = await _get_due(session, due_id)
    try:
        bal_before = due.balance
        await dues_service.record_payment(session, due=due, actor_id=user_id, data=body)
        await audit_service.record(
            session,
            principal=principal,
            action="due.payment",
            entity_type="due",
            entity_id=due.id,
            entity_label=due.description or due.kind,
            changes={
                "amount": [None, body.amount],
                "mode": [None, body.mode],
                "balance": [bal_before, due.balance],
            },
        )
        await dues_service.ensure_followup_after_payment(session, due, datetime.now(UTC))
    except ServiceError as e:
        _raise(e)
    return await _load_due(session, due.id)


@dues_router.post("/{due_id}/write-off", response_model=DueDetailOut)
async def write_off(
    due_id: UUID,
    body: WriteOffIn,
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> DueDetailOut:
    due = await _get_due(session, due_id)
    try:
        bal_before = due.balance
        await dues_service.write_off(session, due=due, reason=body.reason)
        await audit_service.record(
            session,
            principal=principal,
            action="due.write_off",
            entity_type="due",
            entity_id=due.id,
            entity_label=due.description or due.kind,
            changes={"balance": [bal_before, due.balance], "reason": [None, body.reason]},
        )
    except ServiceError as e:
        _raise(e)
    return await _load_due(session, due.id)


@dues_router.get("/{due_id}/payments/{payment_id}/receipt.pdf")
async def payment_receipt_pdf(
    due_id: UUID,
    payment_id: UUID,
    principal: dict = Depends(recovery),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Download a PDF receipt for a single payment on a due."""
    from fastapi.responses import Response

    from app.services import due_receipt_pdf as pdf_svc

    detail = await _load_due(session, due_id)
    pay = next((p for p in detail.payments if p.id == payment_id), None)
    if pay is None:
        raise HTTPException(404, "payment_not_found")
    dealer = await session.get(Dealer, UUID(principal["dealer_id"]))
    data = pdf_svc.generate(
        dealer_name=dealer.name,
        dealer_city=dealer.city,
        dealer_phone=dealer.whatsapp_number,
        customer_name=detail.customer_name,
        customer_phone=detail.customer_phone,
        due_kind=detail.kind,
        due_description=detail.description,
        due_amount=detail.amount,
        due_balance=detail.balance,
        payment_amount=pay.amount,
        payment_mode=pay.mode,
        payment_reference=pay.reference,
        received_on=pay.received_on,
        recorded_by_name=pay.recorded_by_name,
        created_at=pay.created_at,
    )
    fname = f"receipt-{str(payment_id)[:8]}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
