"""Append-only audit trail for owner-sensitive changes.

Write with `record()` inside the same transaction as the change, so a rolled-back change
leaves no audit row and a committed change always has one. Money values are stored as strings
(exact) and only changed fields go into `changes` as {"field": [before, after]}.
"""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, User

# action -> category for the owner's filter chips
CATEGORIES = {
    "team": ("user.invite", "user.update", "user.sessions_revoked", "auth.login"),
    "money": ("job.discount", "due.payment", "due.write_off", "stock.sell", "stock.price"),
    "stock": ("stock.price", "stock.purchase_price", "stock.withdraw", "stock.sell"),
    "settings": ("dealer.profile", "dealer.brief_settings"),
}


def _jsonable(v):
    if isinstance(v, Decimal):
        return f"{v:.2f}"
    if isinstance(v, UUID):
        return str(v)
    if isinstance(v, (date, datetime, time)):
        return v.isoformat(timespec="minutes") if isinstance(v, time) else v.isoformat()
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    return v


def diff(before: dict, after: dict) -> dict:
    """{"field": [before, after]} for fields whose value changed."""
    out = {}
    for k, new in after.items():
        old = before.get(k)
        if _jsonable(old) != _jsonable(new):
            out[k] = [_jsonable(old), _jsonable(new)]
    return out


async def record(
    s: AsyncSession,
    *,
    principal: dict | None,
    action: str,
    entity_type: str,
    entity_id: UUID | str | None = None,
    entity_label: str | None = None,
    changes: dict | None = None,
    dealer_id: UUID | str | None = None,
) -> AuditLog:
    actor_id = UUID(principal["user_id"]) if principal and principal.get("user_id") else None
    actor_name = None
    if actor_id is not None:
        actor_name = await s.scalar(select(User.name).where(User.id == actor_id))
    did = dealer_id or (principal or {}).get("dealer_id")
    row = AuditLog(
        dealer_id=UUID(str(did)) if did else None,
        actor_user_id=actor_id,
        actor_name=actor_name,
        actor_role=(principal or {}).get("role"),
        action=action,
        entity_type=entity_type,
        entity_id=UUID(str(entity_id)) if entity_id else None,
        entity_label=(entity_label or None) and entity_label[:200],
        changes=_jsonable(changes or {}),
    )
    s.add(row)
    await s.flush()
    return row
