from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CustomerDue, Lead, ServiceJob, Task, User
from app.schemas.user import UserInviteIn, UserUpdateIn
from app.security.phone import normalize_phone

ALLOWED_INVITE_ROLES = {"owner", "sales", "recovery", "service"}
OPEN_LEAD_STAGES = ("new", "contacted", "qualified", "visit_planned", "negotiation")
ACTIVE_JOB = ("open", "in_progress", "ready")


class UserError(Exception):
    def __init__(self, code: str, status: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


class RoleNotAllowed(UserError):
    def __init__(self, role: str) -> None:
        super().__init__("role_not_allowed")


async def invite_user(session: AsyncSession, dealer_id: UUID, data: UserInviteIn) -> User:
    if data.role not in ALLOWED_INVITE_ROLES:
        raise RoleNotAllowed(data.role)
    user = User(
        dealer_id=dealer_id,
        name=data.name.strip(),
        phone=normalize_phone(data.phone),
        role=data.role,
    )
    try:
        async with session.begin_nested():
            session.add(user)
    except IntegrityError:
        # users.phone is unique across Agrodesk: one staff profile per phone
        raise UserError("phone_taken", 409) from None
    return user


async def get_user(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.scalar(select(User).where(User.id == user_id))


async def list_staff(session: AsyncSession, dealer_id: UUID) -> list[tuple[User, dict]]:
    """Every user of the dealer with their open workload (RLS + explicit filter)."""
    users = (
        await session.scalars(
            select(User)
            .where(User.dealer_id == dealer_id)
            .order_by(User.active.desc(), (User.role != "owner"), User.name)
        )
    ).all()

    async def counts(stmt) -> dict:
        return dict((await session.execute(stmt)).all())

    leads = await counts(
        select(Lead.owner_user_id, func.count())
        .where(Lead.dealer_id == dealer_id, Lead.stage.in_(OPEN_LEAD_STAGES))
        .group_by(Lead.owner_user_id)
    )
    tasks = await counts(
        select(Task.user_id, func.count())
        .where(Task.dealer_id == dealer_id, Task.status == "pending")
        .group_by(Task.user_id)
    )
    dues = await counts(
        select(CustomerDue.assigned_user_id, func.count())
        .where(CustomerDue.dealer_id == dealer_id, CustomerDue.status == "open")
        .group_by(CustomerDue.assigned_user_id)
    )
    jobs = await counts(
        select(ServiceJob.assigned_user_id, func.count())
        .where(ServiceJob.dealer_id == dealer_id, ServiceJob.status.in_(ACTIVE_JOB))
        .group_by(ServiceJob.assigned_user_id)
    )
    return [
        (
            u,
            {
                "open_leads": leads.get(u.id, 0),
                "pending_tasks": tasks.get(u.id, 0),
                "open_dues": dues.get(u.id, 0),
                "active_jobs": jobs.get(u.id, 0),
            },
        )
        for u in users
    ]


async def _active_owner_count(session: AsyncSession, dealer_id: UUID) -> int:
    return await session.scalar(
        select(func.count()).where(
            User.dealer_id == dealer_id, User.role == "owner", User.active.is_(True)
        )
    )


async def _reassign_work(session: AsyncSession, dealer_id: UUID, src: UUID, dst: UUID) -> None:
    await session.execute(
        update(Lead)
        .where(
            Lead.dealer_id == dealer_id,
            Lead.owner_user_id == src,
            Lead.stage.in_(OPEN_LEAD_STAGES),
        )
        .values(owner_user_id=dst)
    )
    await session.execute(
        update(Task)
        .where(Task.dealer_id == dealer_id, Task.user_id == src, Task.status == "pending")
        .values(user_id=dst)
    )
    await session.execute(
        update(CustomerDue)
        .where(
            CustomerDue.dealer_id == dealer_id,
            CustomerDue.assigned_user_id == src,
            CustomerDue.status == "open",
        )
        .values(assigned_user_id=dst)
    )
    await session.execute(
        update(ServiceJob)
        .where(
            ServiceJob.dealer_id == dealer_id,
            ServiceJob.assigned_user_id == src,
            ServiceJob.status.in_(ACTIVE_JOB),
        )
        .values(assigned_user_id=dst)
    )


async def update_user(
    session: AsyncSession, *, dealer_id: UUID, actor_id: UUID, user: User, data: UserUpdateIn
) -> User:
    """Rename / change role / (de)activate, never leaving the dealer without an active owner.
    Deactivating hands every open lead, pending task, open due and active job to
    `reassign_to` (default: the acting owner)."""
    changed = data.model_dump(exclude_unset=True, exclude={"reassign_to"})
    losing_owner = (
        user.role == "owner"
        and user.active
        and (changed.get("active") is False or changed.get("role", "owner") != "owner")
    )
    if losing_owner and await _active_owner_count(session, dealer_id) <= 1:
        raise UserError("last_owner", 409)
    if user.id == actor_id and changed.get("active") is False:
        raise UserError("cannot_deactivate_self", 409)

    if changed.get("active") is False and user.active:
        target_id = data.reassign_to or actor_id
        target = await session.get(User, target_id)
        if (
            target is None
            or target.dealer_id != dealer_id
            or not target.active
            or target.id == user.id
        ):
            raise UserError("bad_reassign_target")
        await _reassign_work(session, dealer_id, user.id, target.id)

    before = (user.role, user.active)
    if "name" in changed:
        user.name = changed["name"].strip()
    if "role" in changed:
        user.role = changed["role"]
    if "active" in changed:
        user.active = changed["active"]
    if (user.role, user.active) != before:
        user.token_version += 1  # old tokens carry the old role / access: kill them now
    await session.flush()
    return user


async def revoke_sessions(session: AsyncSession, user: User) -> User:
    """Sign out everywhere: every access / refresh token issued so far stops working."""
    user.token_version += 1
    await session.flush()
    return user
