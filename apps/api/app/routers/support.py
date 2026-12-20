"""Customer support API: farmer web chat and dealer support inbox (AGT-09/10)."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_farmer, require_role
from app.deps.db import get_session_platform, get_session_tenant
from app.models import Account, Farmer
from app.schemas.support import (
    PartAvailabilityOut,
    ServiceJobStatusOut,
    SupportAssignIn,
    SupportCaseAckOut,
    SupportCaseCreateIn,
    SupportCaseDetailOut,
    SupportCaseEventOut,
    SupportCaseOut,
    SupportCaseSummaryOut,
    SupportDealerOut,
    SupportMessageIn,
    SupportReplyIn,
    SupportStatusIn,
    SupportSummaryOut,
)
from app.services import support_service

farmer_router = APIRouter(prefix="/v1/farmer/support", tags=["farmer-support"])
dealer_router = APIRouter(prefix="/v1/support", tags=["support"])

support_staff = require_role("owner", "sales", "service")
owner_only = require_role("owner")


def _raise(e: support_service.SupportError):
    raise HTTPException(e.status, e.code) from None


async def _farmer_account(session: AsyncSession, principal: dict) -> tuple[Farmer, Account]:
    farmer = await session.get(Farmer, UUID(principal["farmer_id"]))
    if farmer is None:
        raise HTTPException(404, "not_found")
    if farmer.status == "suspended":
        raise HTTPException(403, "farmer_suspended")
    account = await session.get(Account, farmer.account_id)
    if account is None:
        raise HTTPException(404, "not_found")
    return farmer, account


# ---------------- farmer web support chat ----------------


@farmer_router.get("/dealers", response_model=list[SupportDealerOut])
async def my_dealers(
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> list[dict]:
    """Dealers where the signed-in farmer's phone is a customer record."""
    _farmer, account = await _farmer_account(session, principal)
    return await support_service.list_my_dealers(session, account.id)


@farmer_router.post("/cases", response_model=SupportCaseAckOut, status_code=201)
async def create_case(
    body: SupportCaseCreateIn,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> SupportCaseAckOut:
    _farmer, account = await _farmer_account(session, principal)
    try:
        case, ack = await support_service.create_case(session, account_id=account.id, data=body)
    except support_service.SupportError as e:
        _raise(e)
    return SupportCaseAckOut(
        case_id=case.id,
        case_no=case.case_no,
        category=case.category,
        priority=case.priority,
        status=case.status,
        acknowledged=True,
        message=ack,
        created_at=case.created_at,
    )


@farmer_router.get("/cases", response_model=list[SupportCaseOut])
async def list_my_cases(
    customer_id: UUID | None = Query(default=None),
    limit: int = Query(50, ge=1, le=100),
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> list[dict]:
    _farmer, account = await _farmer_account(session, principal)
    return await support_service.list_my_cases(
        session, account.id, customer_id=customer_id, limit=limit
    )


@farmer_router.get("/cases/{case_id}", response_model=SupportCaseOut)
async def get_my_case(
    case_id: UUID,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> dict:
    _farmer, account = await _farmer_account(session, principal)
    try:
        return await support_service.get_my_case(session, account.id, case_id)
    except support_service.SupportError as e:
        _raise(e)


@farmer_router.post(
    "/cases/{case_id}/messages", response_model=SupportCaseEventOut, status_code=201
)
async def add_my_message(
    case_id: UUID,
    body: SupportMessageIn,
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> dict:
    _farmer, account = await _farmer_account(session, principal)
    try:
        return await support_service.add_my_message(
            session, account_id=account.id, case_id=case_id, body=body.body
        )
    except support_service.SupportError as e:
        _raise(e)


@farmer_router.get("/service-jobs", response_model=list[ServiceJobStatusOut])
async def my_service_jobs(
    customer_id: UUID = Query(...),
    limit: int = Query(20, ge=1, le=50),
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> list[dict]:
    """Status of the signed-in farmer's own service jobs at that dealer."""
    _farmer, account = await _farmer_account(session, principal)
    try:
        return await support_service.my_service_jobs(
            session, account_id=account.id, customer_id=customer_id, limit=limit
        )
    except support_service.SupportError as e:
        _raise(e)


@farmer_router.get("/parts", response_model=list[PartAvailabilityOut])
async def search_parts(
    customer_id: UUID = Query(...),
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(20, ge=1, le=50),
    principal: dict = Depends(get_current_farmer),
    session: AsyncSession = Depends(get_session_platform),
) -> list[dict]:
    """Parts availability at the farmer's own dealer. Prices are never included."""
    _farmer, account = await _farmer_account(session, principal)
    try:
        return await support_service.search_parts(
            session, account_id=account.id, customer_id=customer_id, q=q, limit=limit
        )
    except support_service.SupportError as e:
        _raise(e)


# ---------------- dealer support inbox ----------------


@dealer_router.get("/summary", response_model=SupportSummaryOut)
async def summary(
    _: dict = Depends(support_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    return await support_service.summary(session)


@dealer_router.get("/cases", response_model=list[SupportCaseSummaryOut])
async def list_cases(
    view: Literal["open", "unassigned", "mine", "all"] = Query("open"),
    status: Literal["open", "in_progress", "waiting_customer", "resolved", "closed"] | None = None,
    category: str | None = Query(default=None, max_length=30),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: dict = Depends(support_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[dict]:
    return await support_service.list_cases(
        session,
        view=view,
        status=status,
        category=category,
        user_id=UUID(principal["user_id"]),
        limit=limit,
        offset=offset,
    )


@dealer_router.get("/cases/{case_id}", response_model=SupportCaseDetailOut)
async def get_case(
    case_id: UUID,
    _: dict = Depends(support_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    try:
        return await support_service.get_case(session, case_id)
    except support_service.SupportError as e:
        _raise(e)


@dealer_router.post("/cases/{case_id}/take-over", response_model=SupportCaseDetailOut)
async def take_over(
    case_id: UUID,
    principal: dict = Depends(support_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    try:
        await support_service.take_over(session, case_id, user_id=UUID(principal["user_id"]))
        return await support_service.get_case(session, case_id)
    except support_service.SupportError as e:
        _raise(e)


@dealer_router.post("/cases/{case_id}/assign", response_model=SupportCaseDetailOut)
async def assign(
    case_id: UUID,
    body: SupportAssignIn,
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    try:
        await support_service.assign(
            session,
            case_id,
            assignee_id=body.user_id,
            actor_id=UUID(principal["user_id"]),
        )
        return await support_service.get_case(session, case_id)
    except support_service.SupportError as e:
        _raise(e)


@dealer_router.post("/cases/{case_id}/reply", response_model=SupportCaseEventOut, status_code=201)
async def reply(
    case_id: UUID,
    body: SupportReplyIn,
    principal: dict = Depends(support_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    try:
        event, _case = await support_service.reply(
            session,
            case_id,
            user_id=UUID(principal["user_id"]),
            body=body.body,
            client_key=body.client_key,
        )
    except support_service.SupportError as e:
        _raise(e)
    return {
        "id": event.id,
        "type": event.type,
        "body": event.body,
        "payload": event.payload,
        "actor_type": event.actor_type,
        "actor_id": event.actor_id,
        "created_at": event.created_at,
    }


@dealer_router.post("/cases/{case_id}/status", response_model=SupportCaseDetailOut)
async def set_status(
    case_id: UUID,
    body: SupportStatusIn,
    principal: dict = Depends(support_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    try:
        await support_service.set_status(
            session, case_id, user_id=UUID(principal["user_id"]), status=body.status
        )
        return await support_service.get_case(session, case_id)
    except support_service.SupportError as e:
        _raise(e)
