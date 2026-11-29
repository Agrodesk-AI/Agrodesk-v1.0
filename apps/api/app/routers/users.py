from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.models import User
from app.schemas.user import StaffOut, UserInviteIn, UserOut, UserUpdateIn
from app.services import audit_service, user_service

router = APIRouter(prefix="/v1/users", tags=["users"])
manager = require_role("owner", "platform_admin")


def _out(u: User) -> UserOut:
    return UserOut(
        id=u.id, dealer_id=u.dealer_id, name=u.name, phone=u.phone, role=u.role, active=u.active
    )


def _dealer(principal: dict) -> UUID:
    if principal["dealer_id"] is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "no_dealer_scope")
    return UUID(principal["dealer_id"])


def _raise(e: user_service.UserError):
    raise HTTPException(e.status, e.code) from None


@router.get("", response_model=list[StaffOut])
async def list_staff(
    principal: dict = Depends(manager),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[StaffOut]:
    rows = await user_service.list_staff(session, _dealer(principal))
    return [StaffOut(**_out(u).model_dump(), **load) for u, load in rows]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def invite(
    body: UserInviteIn,
    principal: dict = Depends(manager),
    session: AsyncSession = Depends(get_session_tenant),
) -> UserOut:
    try:
        u = await user_service.invite_user(session, _dealer(principal), body)
    except user_service.UserError as e:
        _raise(e)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad_phone") from None
    await audit_service.record(
        session,
        principal=principal,
        action="user.invite",
        entity_type="user",
        entity_id=u.id,
        entity_label=u.name,
        changes={"role": [None, u.role], "phone": [None, u.phone]},
    )
    return _out(u)


@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: UUID,
    principal: dict = Depends(manager),
    session: AsyncSession = Depends(get_session_tenant),
) -> UserOut:
    u = await user_service.get_user(session, user_id)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return _out(u)


async def _update(session, principal, user_id: UUID, body: UserUpdateIn) -> UserOut:
    dealer_id = _dealer(principal)
    u = await user_service.get_user(session, user_id)  # RLS: own dealer only
    if u is None or u.dealer_id != dealer_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    before = {"name": u.name, "role": u.role, "active": u.active}
    try:
        u = await user_service.update_user(
            session,
            dealer_id=dealer_id,
            actor_id=UUID(principal["user_id"]),
            user=u,
            data=body,
        )
    except user_service.UserError as e:
        _raise(e)
    changes = audit_service.diff(before, {"name": u.name, "role": u.role, "active": u.active})
    if changes:
        if body.reassign_to and "active" in changes:
            changes["reassigned_to"] = [None, str(body.reassign_to)]
        await audit_service.record(
            session,
            principal=principal,
            action="user.update",
            entity_type="user",
            entity_id=u.id,
            entity_label=u.name,
            changes=changes,
        )
    return _out(u)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: UUID,
    body: UserUpdateIn,
    principal: dict = Depends(manager),
    session: AsyncSession = Depends(get_session_tenant),
) -> UserOut:
    return await _update(session, principal, user_id, body)


@router.delete("/{user_id}", response_model=UserOut)
async def deactivate(
    user_id: UUID,
    principal: dict = Depends(manager),
    session: AsyncSession = Depends(get_session_tenant),
) -> UserOut:
    """Kept for older clients; same guards + reassignment as PATCH active=false."""
    return await _update(session, principal, user_id, UserUpdateIn(active=False))


@router.post("/{user_id}/sign-out", response_model=UserOut)
async def sign_out_everywhere(
    user_id: UUID,
    principal: dict = Depends(manager),
    session: AsyncSession = Depends(get_session_tenant),
) -> UserOut:
    """Owner signs a staff member out of every device (lost phone, shared phone)."""
    u = await user_service.get_user(session, user_id)
    if u is None or u.dealer_id != _dealer(principal):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    await user_service.revoke_sessions(session, u)
    await audit_service.record(
        session,
        principal=principal,
        action="user.sessions_revoked",
        entity_type="user",
        entity_id=u.id,
        entity_label=u.name,
    )
    return _out(u)
