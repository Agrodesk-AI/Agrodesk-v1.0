"""Owner-only activity log (append-only audit_log)."""

import csv
import io
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.models import AuditLog
from app.services.audit_service import CATEGORIES

router = APIRouter(prefix="/v1/audit", tags=["audit"])
owner_only = require_role("owner")


class AuditOut(BaseModel):
    id: UUID
    at: datetime
    actor_name: str | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: UUID | None
    entity_label: str | None
    changes: dict


@router.get("", response_model=list[AuditOut])
async def list_audit(
    category: Literal["all", "team", "money", "stock", "settings"] = Query("all"),
    before: datetime | None = Query(None, description="keyset paging: rows older than this"),
    limit: int = Query(50, ge=1, le=200),
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[AuditLog]:
    q = select(AuditLog).where(AuditLog.dealer_id == UUID(principal["dealer_id"]))
    if category != "all":
        q = q.where(AuditLog.action.in_(CATEGORIES[category]))
    if before is not None:
        q = q.where(AuditLog.at < before)
    return list((await session.scalars(q.order_by(AuditLog.at.desc()).limit(limit))).all())


CSV_COLS = ["at", "actor_name", "actor_role", "action", "entity_type", "entity_label", "changes"]
EXPORT_LIMIT = 10_000


def _changes_text(changes: dict) -> str:
    parts = []
    for field, pair in changes.items():
        if isinstance(pair, list) and len(pair) == 2:
            parts.append(f"{field}: {pair[0]} → {pair[1]}")
        else:
            parts.append(f"{field}: {pair}")
    return "; ".join(parts)


@router.get("/export")
async def export_audit(
    category: Literal["all", "team", "money", "stock", "settings"] = Query("all"),
    principal: dict = Depends(owner_only),
    session: AsyncSession = Depends(get_session_tenant),
) -> StreamingResponse:
    q = select(AuditLog).where(AuditLog.dealer_id == UUID(principal["dealer_id"]))
    if category != "all":
        q = q.where(AuditLog.action.in_(CATEGORIES[category]))
    rows = (await session.scalars(q.order_by(AuditLog.at.desc()).limit(EXPORT_LIMIT))).all()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLS)
    for r in rows:
        w.writerow(
            [
                r.at.isoformat(),
                r.actor_name or "",
                r.actor_role or "",
                r.action,
                r.entity_type,
                r.entity_label or "",
                _changes_text(r.changes),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="audit_{category}.csv"'},
    )
