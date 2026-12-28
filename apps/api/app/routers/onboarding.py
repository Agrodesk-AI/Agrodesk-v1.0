from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user, get_principal, require_role
from app.deps.db import get_session_platform
from app.schemas.onboarding import (
    AdminRejectIn,
    ContactHoursIn,
    OnboardingListOut,
    OnboardingStartIn,
    OnboardingStatusOut,
    OnboardingSubmitOut,
    ServiceAreasIn,
    StaffInviteIn,
)
from app.services import onboarding_service

router = APIRouter(prefix="/v1/onboarding", tags=["onboarding"])
admin_router = APIRouter(prefix="/v1/admin/onboarding", tags=["admin"])


# --- Wizard endpoints (account-level auth, no dealer yet) ---


@router.post("/start", status_code=status.HTTP_201_CREATED)
async def start(
    body: OnboardingStartIn,
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
):
    """Create dealer + owner from wizard step 1."""
    if principal["kind"] != "account":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "account_token_required")
    try:
        dealer, owner = await onboarding_service.start_onboarding(
            session, body, principal["user_id"]
        )
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from None
    return {
        "dealer_id": dealer.id,
        "owner_id": owner.id,
        "onboarding_status": dealer.onboarding_status,
    }


@router.put("/contact-hours")
async def update_contact_hours(
    body: ContactHoursIn,
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
):
    """Wizard step 2b: set contact + hours."""
    dealer = await _get_onboarding_dealer(session, principal)
    if dealer.onboarding_status == "pending_review":
        raise HTTPException(409, "already_submitted")
    if body.whatsapp_number is not None:
        dealer.whatsapp_number = body.whatsapp_number
    if body.address is not None:
        dealer.address = body.address
    if body.business_hours is not None:
        dealer.business_hours = body.business_hours
    dealer.brief_time = body.brief_time
    checklist = dict(dealer.setup_checklist or {})
    checklist["contact_hours"] = True
    dealer.setup_checklist = checklist
    return {"ok": True}


@router.put("/service-areas")
async def update_service_areas(
    body: ServiceAreasIn,
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
):
    """Wizard step 2d: pick tehsils."""
    dealer = await _get_onboarding_dealer(session, principal)
    if dealer.onboarding_status == "pending_review":
        raise HTTPException(409, "already_submitted")
    try:
        count = await onboarding_service.set_service_areas(session, dealer.id, body.tehsil_codes)
    except ValueError:
        raise HTTPException(422, "unknown_tehsil") from None
    checklist = dict(dealer.setup_checklist or {})
    checklist["service_areas"] = True
    dealer.setup_checklist = checklist
    return {"areas_set": count}


@router.post("/invite-staff")
async def invite_staff(
    body: list[StaffInviteIn],
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
):
    """Wizard step 2c: invite team (optional)."""
    from app.models.user import User
    from app.security.phone import normalize_phone

    dealer = await _get_onboarding_dealer(session, principal)
    from sqlalchemy.exc import IntegrityError

    pending = dealer.onboarding_status == "pending_review"
    if not pending and dealer.onboarding_status != "active":
        raise HTTPException(409, "submit_first")
    checklist = dict(dealer.setup_checklist or {})
    staged = list(checklist.get("pending_staff", []))
    created = []
    for invite in body:
        try:
            phone = normalize_phone(invite.phone)
        except ValueError:
            raise HTTPException(422, "bad_phone") from None
        user = User(
            dealer_id=dealer.id,
            name=invite.name.strip(),
            active=not pending,
            phone=phone,
            role=invite.role,
        )
        session.add(user)
        try:
            await session.flush()
        except IntegrityError:
            raise HTTPException(409, "staff_unavailable") from None
        if pending:
            staged.append(str(user.id))
        created.append(invite.name)
    if pending:
        dealer.setup_checklist = {**checklist, "pending_staff": staged}
    return {"invited": created}


@router.post("/submit", response_model=OnboardingSubmitOut)
async def submit_for_review(
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
):
    """Submit wizard for admin review."""
    dealer = await _get_onboarding_dealer(session, principal)
    try:
        await onboarding_service.submit_for_review(session, dealer.id)
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from None
    return OnboardingSubmitOut(
        status="pending_review",
        message="Submitted for review. You will be notified when approved.",
    )


@router.get("/status", response_model=OnboardingStatusOut)
async def onboarding_status(
    principal: dict = Depends(get_principal),
    session: AsyncSession = Depends(get_session_platform),
):
    """Check current onboarding status + checklist."""
    dealer = await _get_onboarding_dealer(session, principal, read_only=True)
    return OnboardingStatusOut(
        id=dealer.id,
        name=dealer.name,
        onboarding_status=dealer.onboarding_status,
        setup_checklist=dealer.setup_checklist or {},
    )


# --- Admin endpoints ---


@admin_router.get("/pending", response_model=list[OnboardingListOut])
async def list_pending(
    _: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
):
    """List dealers awaiting review."""
    dealers = await onboarding_service.list_pending(session)
    return [
        OnboardingListOut(
            id=d.id,
            name=d.name,
            brands=d.brands,
            city=d.city,
            state=d.state,
            onboarding_status=d.onboarding_status,
            created_at=d.created_at.isoformat(),
        )
        for d in dealers
    ]


@admin_router.post("/{dealer_id}/approve")
async def approve(
    dealer_id: UUID,
    _: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
):
    """Approve dealer onboarding → active."""
    try:
        dealer = await onboarding_service.approve_dealer(session, dealer_id)
    except ValueError:
        raise HTTPException(status.HTTP_409_CONFLICT, "not_pending_review") from None
    return {"status": dealer.onboarding_status}


@admin_router.post("/{dealer_id}/reject")
async def reject(
    dealer_id: UUID,
    body: AdminRejectIn,
    _: dict = Depends(require_role("platform_admin")),
    session: AsyncSession = Depends(get_session_platform),
):
    """Reject dealer onboarding with reason."""
    try:
        dealer = await onboarding_service.reject_dealer(session, dealer_id, body.reason)
    except ValueError:
        raise HTTPException(status.HTTP_409_CONFLICT, "not_pending_review") from None
    return {"status": dealer.onboarding_status}


# --- Helpers ---


async def _get_onboarding_dealer(
    session: AsyncSession, principal: dict, *, read_only: bool = False
):
    """Resolve dealer from principal (account or staff token)."""
    from sqlalchemy import select

    from app.models.dealer import Dealer
    from app.models.user import User

    # Account token: find the owner user linked to this account
    if principal["kind"] == "account":
        user = await session.scalar(
            select(User).where(User.account_id == principal["user_id"], User.role == "owner")
        )
    elif principal.get("dealer_id") and principal.get("role") == "owner":
        await get_current_user(principal)
        user = await session.scalar(
            select(User).where(User.id == principal["user_id"], User.role == "owner")
        )
    else:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "no_dealer")

    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no_onboarding_dealer")
    dealer = await session.get(Dealer, user.dealer_id, with_for_update=not read_only)
    if dealer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no_onboarding_dealer")
    if principal["kind"] == "account" and dealer.onboarding_status == "active" and not read_only:
        raise HTTPException(403, "staff_token_required")
    return dealer
