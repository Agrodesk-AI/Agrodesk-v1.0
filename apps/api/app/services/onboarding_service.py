from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dealer import Dealer
from app.models.location import DealerServiceArea
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.models.user import User
from app.schemas.onboarding import OnboardingStartIn
from app.security.phone import normalize_phone


async def start_onboarding(
    session: AsyncSession, data: OnboardingStartIn, account_id: str
) -> tuple[Dealer, User]:
    """Create dealer + owner from wizard step 1. Assign free plan."""
    dealer = Dealer(
        name=data.name,
        brands=data.brands,
        city=data.city,
        district=data.district,
        state=data.state,
        default_language=data.default_language,
        business_type=data.business_type,
        gst_number=data.gst_number,
        onboarding_status="pending",
        setup_checklist={
            "business_details": True,
            "contact_hours": False,
            "service_areas": False,
            "kb_uploaded": False,
        },
    )
    session.add(dealer)
    await session.flush()

    owner = User(
        dealer_id=dealer.id,
        name=data.owner_name,
        phone=normalize_phone(data.owner_phone),
        role="owner",
        account_id=account_id,
    )
    session.add(owner)
    await session.flush()

    # Auto-assign free plan
    free_plan = await session.scalar(select(Plan).where(Plan.name == "free"))
    if free_plan:
        sub = Subscription(dealer_id=dealer.id, plan_id=free_plan.id, status="active")
        session.add(sub)
        await session.flush()

    return dealer, owner


async def set_service_areas(
    session: AsyncSession, dealer_id: UUID, tehsil_codes: list[int]
) -> int:
    """Replace dealer service areas with given tehsil codes."""
    # Remove existing
    existing = await session.scalars(
        select(DealerServiceArea).where(DealerServiceArea.dealer_id == dealer_id)
    )
    for area in existing:
        await session.delete(area)
    await session.flush()

    # Add new
    for code in tehsil_codes:
        session.add(DealerServiceArea(dealer_id=dealer_id, tehsil_id=code))
    await session.flush()
    return len(tehsil_codes)


async def submit_for_review(session: AsyncSession, dealer_id: UUID) -> Dealer:
    """Move dealer from pending → pending_review."""
    dealer = await session.get(Dealer, dealer_id)
    if dealer.onboarding_status != "pending":
        raise ValueError("already_submitted")
    dealer.onboarding_status = "pending_review"
    return dealer


async def approve_dealer(session: AsyncSession, dealer_id: UUID) -> Dealer:
    """Admin approves onboarding → active."""
    dealer = await session.get(Dealer, dealer_id)
    if dealer.onboarding_status != "pending_review":
        raise ValueError("not_pending_review")
    dealer.onboarding_status = "active"
    dealer.status = "active"
    dealer.onboarding_completed_at = datetime.now(UTC)
    return dealer


async def reject_dealer(
    session: AsyncSession, dealer_id: UUID, reason: str
) -> Dealer:
    """Admin rejects onboarding → back to pending with reason."""
    dealer = await session.get(Dealer, dealer_id)
    if dealer.onboarding_status != "pending_review":
        raise ValueError("not_pending_review")
    dealer.onboarding_status = "pending"
    checklist = dealer.setup_checklist or {}
    checklist["rejection_reason"] = reason
    dealer.setup_checklist = checklist
    return dealer


async def list_pending(session: AsyncSession) -> list[Dealer]:
    """List dealers awaiting admin review."""
    result = await session.scalars(
        select(Dealer)
        .where(Dealer.onboarding_status == "pending_review")
        .order_by(Dealer.created_at)
    )
    return list(result)
