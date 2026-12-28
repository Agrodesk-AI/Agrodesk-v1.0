from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Account, Farmer
from app.models.dealer import Dealer
from app.models.location import DealerServiceArea, District, State, Tehsil
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.models.user import User
from app.schemas.onboarding import OnboardingStartIn


async def start_onboarding(
    session: AsyncSession, data: OnboardingStartIn, account_id: str
) -> tuple[Dealer, User]:
    """Create dealer + owner from wizard step 1. Assign free plan."""
    account = await session.get(Account, UUID(account_id), with_for_update=True)
    if account is None or account.locked:
        raise ValueError("no_such_account")
    if await session.scalar(select(User.id).where(User.phone == account.phone)) or (
        await session.scalar(select(Farmer.id).where(Farmer.account_id == account.id))
    ):
        raise ValueError("already_onboarded")
    if (
        not data.name.strip()
        or not data.owner_name.strip()
        or not any(b.strip() for b in data.brands)
    ):
        raise ValueError("incomplete_details")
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
        phone=account.phone,
        active=False,
        role="owner",
        account_id=account.id,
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


async def set_service_areas(session: AsyncSession, dealer_id: UUID, tehsil_codes: list[int]) -> int:
    """Replace dealer service areas with given tehsil codes."""
    tehsil_codes = list(dict.fromkeys(tehsil_codes))
    places = (
        await session.execute(
            select(Tehsil.id, District.name_en, State.name_en)
            .join(District, District.id == Tehsil.district_id)
            .join(State, State.id == District.state_id)
            .where(Tehsil.id.in_(tehsil_codes))
        )
    ).all()
    if not places or len(places) != len(tehsil_codes):
        raise ValueError("unknown_tehsil")
    dealer = await session.get(Dealer, dealer_id)
    if dealer is None:
        raise ValueError("unknown_dealer")
    if not dealer.district:
        _, district, state = next(row for row in places if row[0] == tehsil_codes[0])
        dealer.district = district
        dealer.state = state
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
    if dealer is None or dealer.onboarding_status != "pending":
        raise ValueError("already_submitted")
    if not dealer.business_hours or not await session.scalar(
        select(DealerServiceArea.tehsil_id).where(DealerServiceArea.dealer_id == dealer.id)
    ):
        raise ValueError("incomplete_setup")
    dealer.onboarding_status = "pending_review"
    return dealer


async def approve_dealer(session: AsyncSession, dealer_id: UUID) -> Dealer:
    """Admin approves onboarding → active."""
    dealer = await session.get(Dealer, dealer_id, with_for_update=True)
    if dealer is None or dealer.onboarding_status != "pending_review":
        raise ValueError("not_pending_review")
    dealer.onboarding_status = "active"
    owner = await session.scalar(
        select(User).where(User.dealer_id == dealer.id, User.role == "owner")
    )
    if owner is not None:
        owner.active = True
    checklist = dict(dealer.setup_checklist or {})
    staged = [UUID(key) for key in checklist.pop("pending_staff", [])]
    if staged:
        for member in await session.scalars(
            select(User).where(User.dealer_id == dealer_id, User.id.in_(staged))
        ):
            member.active = True
    dealer.setup_checklist = checklist
    dealer.status = "active"
    dealer.onboarding_completed_at = datetime.now(UTC)
    return dealer


async def reject_dealer(session: AsyncSession, dealer_id: UUID, reason: str) -> Dealer:
    """Admin rejects onboarding → back to pending with reason."""
    dealer = await session.get(Dealer, dealer_id, with_for_update=True)
    if dealer is None or dealer.onboarding_status != "pending_review":
        raise ValueError("not_pending_review")
    dealer.onboarding_status = "pending"
    checklist = dict(dealer.setup_checklist or {})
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
