"""Used stock (owner + sales) and signed media delivery."""

from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core import media
from app.deps.auth import require_role
from app.deps.db import get_session_platform, get_session_tenant
from app.models import Customer, Lead, StockPhoto, UsedStock
from app.models.audit import AuditLog
from app.schemas.media import MediaUploadIn, MediaUploadOut
from app.schemas.stock import (
    BrowseOut,
    BulkImportOut,
    InterestIn,
    LeadStockMatchOut,
    LinkOut,
    PhotoOut,
    PriceChangeOut,
    PublicListingOut,
    ReserveIn,
    RevokeIn,
    SellIn,
    ShareIn,
    ShareOut,
    StockCreateIn,
    StockLeadMatchOut,
    StockOut,
    StockSummaryOut,
    StockUpdateIn,
    WithdrawIn,
)
from app.services import audit_service, media_upload, stock_match_service, stock_service
from app.services.service_job_service import ServiceError, today_ist

router = APIRouter(prefix="/v1/stock", tags=["stock"])
media_router = APIRouter(prefix="/v1/media", tags=["media"])
public_router = APIRouter(prefix="/v1/public", tags=["public"])
stock_staff = require_role("owner", "sales")
stock_owner = require_role("owner")

Reserved = aliased(Customer)
Sold = aliased(Customer)


def _raise(e: ServiceError):
    raise HTTPException(e.status, e.code) from None


def _ids(principal: dict) -> tuple[UUID, UUID]:
    return UUID(principal["dealer_id"]), UUID(principal["user_id"])


async def _photos(session: AsyncSession, stock_ids: list[UUID]) -> dict[UUID, list[PhotoOut]]:
    out: dict[UUID, list[PhotoOut]] = {i: [] for i in stock_ids}
    if not stock_ids:
        return out
    rows = await session.scalars(
        select(StockPhoto)
        .where(StockPhoto.stock_id.in_(stock_ids))
        .order_by(StockPhoto.stock_id, StockPhoto.sort, StockPhoto.created_at)
    )
    for p in rows:
        out[p.stock_id].append(
            PhotoOut(id=p.id, url=media.signed_url(p.storage_key), width=p.width, height=p.height)
        )
    return out


def _query():
    return (
        select(UsedStock, Reserved, Sold)
        .outerjoin(Reserved, Reserved.id == UsedStock.reserved_customer_id)
        .outerjoin(Sold, Sold.id == UsedStock.sold_customer_id)
    )


async def _outs(session: AsyncSession, rows, principal: dict) -> list[StockOut]:
    is_owner = principal["role"] == "owner"
    today = today_ist()
    photos = await _photos(session, [s.id for s, _, _ in rows])
    counts = await stock_match_service.match_counts(session, [s for s, _, _ in rows])
    out = []
    for s, res, sold in rows:
        out.append(
            StockOut(
                id=s.id,
                kind=s.kind,
                brand=s.brand,
                model=s.model,
                year=s.year,
                hours=s.hours,
                hp=s.hp,
                registration_no=s.registration_no,
                condition=s.condition,
                description=s.description,
                remarks=s.remarks,
                asking_price=s.asking_price,
                purchase_price=s.purchase_price if is_owner else None,
                acquired_on=s.acquired_on,
                days_in_stock=stock_service.days_in_stock(s, today),
                status=s.status,
                reserved_customer_name=res.name if res else None,
                reserved_customer_phone=res.phone if res else None,
                reserved_until=s.reserved_until,
                sold_customer_name=sold.name if sold else None,
                sold_price=s.sold_price,
                sold_at=s.sold_at,
                withdrawn_reason=s.withdrawn_reason,
                due_id=(
                    await stock_service.linked_due_id(session, s.id) if s.status == "sold" else None
                ),
                photos=photos[s.id],
                match_count=counts.get(s.id) if s.status == "available" else None,
                created_at=s.created_at,
            )
        )
    return out


async def _one(session: AsyncSession, stock_id: UUID, principal: dict) -> StockOut:
    row = (await session.execute(_query().where(UsedStock.id == stock_id))).first()
    if row is None:
        raise HTTPException(404, "not_found")
    return (await _outs(session, [row], principal))[0]


async def _get(session: AsyncSession, stock_id: UUID) -> UsedStock:
    s = await session.get(UsedStock, stock_id)  # RLS: own dealer only
    if s is None:
        raise HTTPException(404, "not_found")
    return s


# ---------------- stock ----------------


@router.get("/summary", response_model=StockSummaryOut)
async def stock_summary(
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockSummaryOut:
    dealer_id, _ = _ids(principal)
    return StockSummaryOut(**await stock_service.summary(session, dealer_id))


def _apply_ageing_filter(q, bucket: str):
    """Filter stock query by ageing bucket based on days since acquired."""
    today = today_ist()
    cut_30 = today - timedelta(days=30)
    cut_60 = today - timedelta(days=60)
    cut_90 = today - timedelta(days=90)
    if bucket == "fresh":
        q = q.where(UsedStock.acquired_on > cut_30)
    elif bucket == "mid":
        q = q.where(UsedStock.acquired_on <= cut_30, UsedStock.acquired_on > cut_60)
    elif bucket == "old":
        q = q.where(UsedStock.acquired_on <= cut_60, UsedStock.acquired_on > cut_90)
    elif bucket == "critical":
        q = q.where(UsedStock.acquired_on <= cut_90)
    return q


@router.get("", response_model=list[StockOut])
async def list_stock(
    view: Literal["open", "sold", "withdrawn", "all"] = "open",
    kind: Literal["tractor", "implement"] | None = None,
    aged: Literal["fresh", "mid", "old", "critical"] | None = None,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[StockOut]:
    """List stock with optional ageing-bucket filter (open view only)."""
    q = _query()
    if view == "open":
        q = q.where(UsedStock.status.in_(stock_service.OPEN)).order_by(UsedStock.acquired_on)
    else:
        if view != "all":
            q = q.where(UsedStock.status == view)
        q = q.order_by(UsedStock.updated_at.desc())
    if kind:
        q = q.where(UsedStock.kind == kind)
    if aged:
        q = _apply_ageing_filter(q, aged)
    rows = (await session.execute(q.limit(300))).all()
    return await _outs(session, rows, principal)


@router.post("", response_model=StockOut, status_code=201)
async def create_stock(
    body: StockCreateIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    dealer_id, user_id = _ids(principal)
    if principal["role"] != "owner":
        body.purchase_price = None  # purchase price is owner-only, in and out
    try:
        s = await stock_service.create(session, dealer_id=dealer_id, actor_id=user_id, data=body)
    except ServiceError as e:
        _raise(e)
    return await _one(session, s.id, principal)


@router.post("/import", response_model=BulkImportOut)
async def import_stock(
    file: UploadFile = File(...),
    principal: dict = Depends(stock_owner),
    session: AsyncSession = Depends(get_session_tenant),
) -> BulkImportOut:
    """Bulk-import stock items from a CSV file (owner only)."""
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(413, "file_too_large")
    dealer_id, user_id = _ids(principal)
    result = await stock_service.bulk_import(
        session,
        dealer_id=dealer_id,
        actor_id=user_id,
        raw_csv=raw,
    )
    return BulkImportOut(**result)


@router.get("/{stock_id}", response_model=StockOut)
async def get_stock(
    stock_id: UUID,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    return await _one(session, stock_id, principal)


@router.patch("/{stock_id}", response_model=StockOut)
async def update_stock(
    stock_id: UUID,
    body: StockUpdateIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    if principal["role"] != "owner" and "purchase_price" in body.model_fields_set:
        raise HTTPException(403, "purchase_price_owner_only")
    s = await _get(session, stock_id)
    before = {"asking_price": s.asking_price, "purchase_price": s.purchase_price}
    try:
        await stock_service.update(session, s, body)
    except ServiceError as e:
        _raise(e)
    label = f"{s.brand} {s.model}"
    for field, action in (
        ("asking_price", "stock.price"),
        ("purchase_price", "stock.purchase_price"),
    ):
        ch = audit_service.diff({field: before[field]}, {field: getattr(s, field)})
        if ch:
            await audit_service.record(
                session,
                principal=principal,
                action=action,
                entity_type="stock",
                entity_id=s.id,
                entity_label=label,
                changes=ch,
            )
    return await _one(session, s.id, principal)


@router.get("/{stock_id}/price-history", response_model=list[PriceChangeOut])
async def price_history(
    stock_id: UUID,
    principal: dict = Depends(require_role("owner")),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[PriceChangeOut]:
    await _get(session, stock_id)
    rows = (
        await session.scalars(
            select(AuditLog)
            .where(AuditLog.action == "stock.price", AuditLog.entity_id == stock_id)
            .order_by(AuditLog.at.desc())
        )
    ).all()
    out: list[PriceChangeOut] = []
    for r in rows:
        prices = (r.changes or {}).get("asking_price")
        if not prices or len(prices) < 2:
            continue
        out.append(
            PriceChangeOut(
                old_price=prices[0],
                new_price=prices[1],
                changed_by=r.actor_name,
                at=r.at,
            )
        )
    return out


@router.post("/{stock_id}/reserve", response_model=StockOut)
async def reserve(
    stock_id: UUID,
    body: ReserveIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    s = await _get(session, stock_id)
    try:
        await stock_service.reserve(session, stock=s, data=body)
    except ServiceError as e:
        _raise(e)
    return await _one(session, s.id, principal)


@router.post("/{stock_id}/release", response_model=StockOut)
async def release(
    stock_id: UUID,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    s = await _get(session, stock_id)
    try:
        await stock_service.release(session, stock=s)
    except ServiceError as e:
        _raise(e)
    return await _one(session, s.id, principal)


@router.post("/{stock_id}/withdraw", response_model=StockOut)
async def withdraw(
    stock_id: UUID,
    body: WithdrawIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    s = await _get(session, stock_id)
    try:
        await stock_service.withdraw(session, stock=s, reason=body.reason)
        await audit_service.record(
            session,
            principal=principal,
            action="stock.withdraw",
            entity_type="stock",
            entity_id=s.id,
            entity_label=f"{s.brand} {s.model}",
            changes={"reason": [None, body.reason]},
        )
    except ServiceError as e:
        _raise(e)
    return await _one(session, s.id, principal)


@router.post("/{stock_id}/sell", response_model=StockOut)
async def sell(
    stock_id: UUID,
    body: SellIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    _, user_id = _ids(principal)
    s = await _get(session, stock_id)
    try:
        await stock_service.sell(session, stock=s, actor_id=user_id, data=body)
        await audit_service.record(
            session,
            principal=principal,
            action="stock.sell",
            entity_type="stock",
            entity_id=s.id,
            entity_label=f"{s.brand} {s.model}",
            changes={
                "sold_price": [None, body.sold_price],
                "asking_price": [s.asking_price, None],
                "received": [None, body.amount_received],
            },
        )
    except ServiceError as e:
        _raise(e)
    return await _one(session, s.id, principal)


# ---------------- photos ----------------


@router.post("/{stock_id}/photos/upload", response_model=MediaUploadOut | None)
async def prepare_photo(
    stock_id: UUID,
    body: MediaUploadIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> MediaUploadOut | None:
    stock = await _get(session, stock_id)
    return media_upload.prepare(
        body.size,
        dealer=str(stock.dealer_id),
        actor=str(principal["user_id"]),
        target=f"stock:{stock_id}",
    )


@router.post("/{stock_id}/photos", response_model=StockOut, status_code=201)
async def upload_photo(
    stock_id: UUID,
    file: UploadFile | None = File(None),
    ticket: str | None = Form(None),
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    s = await _get(session, stock_id)
    raw, upload_id = await media_upload.read(
        file,
        ticket,
        dealer=str(s.dealer_id),
        actor=str(principal["user_id"]),
        target=f"stock:{stock_id}",
    )
    try:
        await stock_service.add_photo(session, stock=s, raw=raw, upload_id=upload_id)
    except ServiceError as e:
        _raise(e)
    return await _one(session, s.id, principal)


@router.delete("/{stock_id}/photos/{photo_id}", response_model=StockOut)
async def delete_photo(
    stock_id: UUID,
    photo_id: UUID,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    photo = await session.get(StockPhoto, photo_id)
    if photo is None or photo.stock_id != stock_id:
        raise HTTPException(404, "not_found")
    await stock_service.delete_photo(session, photo)
    return await _one(session, stock_id, principal)


@router.post("/{stock_id}/photos/{photo_id}/cover", response_model=StockOut)
async def make_cover(
    stock_id: UUID,
    photo_id: UUID,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> StockOut:
    s = await _get(session, stock_id)
    try:
        await stock_service.make_cover(session, s, photo_id)
    except ServiceError as e:
        _raise(e)
    return await _one(session, stock_id, principal)


# ---------------- stock <-> leads ----------------


async def _lead(session: AsyncSession, lead_id: UUID) -> Lead:
    lead = await session.get(Lead, lead_id)  # RLS: own dealer only
    if lead is None:
        raise HTTPException(404, "lead_not_found")
    return lead


@router.get("/for-lead/{lead_id}", response_model=list[LeadStockMatchOut])
async def stock_for_lead(
    lead_id: UUID,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[dict]:
    return await stock_match_service.matches_for_lead(session, await _lead(session, lead_id))


@router.get("/{stock_id}/matches", response_model=list[StockLeadMatchOut])
async def stock_matches(
    stock_id: UUID,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[dict]:
    return await stock_match_service.matches_for_stock(session, await _get(session, stock_id))


@router.post("/{stock_id}/share", response_model=ShareOut, status_code=201)
async def share_stock(
    stock_id: UUID,
    body: ShareIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> ShareOut:
    stock = await _get(session, stock_id)
    lead = await _lead(session, body.lead_id)
    try:
        link, row = await stock_match_service.share(
            session,
            lead=lead,
            stock=stock,
            user_id=_ids(principal)[1],
            client_key=body.client_key,
        )
    except ServiceError as e:
        _raise(e)
    return ShareOut(channel=row.kind, outbox_id=row.id, link=stock_match_service._link_out(link))


@router.post("/{stock_id}/interest", status_code=204)
async def stock_interest(
    stock_id: UUID,
    body: InterestIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> Response:
    stock = await _get(session, stock_id)
    lead = await _lead(session, body.lead_id)
    try:
        await stock_match_service.set_interest(
            session, lead=lead, stock=stock, status=body.status, user_id=_ids(principal)[1]
        )
    except ServiceError as e:
        _raise(e)
    return Response(status_code=204)


@router.post("/{stock_id}/revoke", response_model=LinkOut, status_code=200)
async def revoke_link(
    stock_id: UUID,
    body: RevokeIn,
    principal: dict = Depends(stock_staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> LinkOut:
    stock = await _get(session, stock_id)
    lead = await _lead(session, body.lead_id)
    try:
        link = await stock_match_service.revoke(
            session, lead=lead, stock=stock, user_id=_ids(principal)[1]
        )
    except ServiceError as e:
        _raise(e)
    return LinkOut(**stock_match_service._link_out(link))


# ---------------- public browse (no login, all dealers) ----------------


@public_router.get("/stock/browse", response_model=BrowseOut)
async def browse_stock(
    kind: Literal["tractor", "implement"] | None = None,
    brand: str | None = Query(default=None, max_length=100),
    hp_min: int | None = Query(default=None, ge=1, le=300),
    hp_max: int | None = Query(default=None, ge=1, le=300),
    price_max: int | None = Query(default=None, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session_platform),
) -> BrowseOut:
    return await stock_match_service.browse(
        session,
        kind=kind,
        brand=brand,
        hp_min=hp_min,
        hp_max=hp_max,
        price_max=price_max,
        limit=limit,
        offset=offset,
    )


# ---------------- public listing (customer-facing, signed token, no login) ----------------


@public_router.get("/listings/{token}", response_model=PublicListingOut)
async def public_listing(
    token: str, response: Response, session: AsyncSession = Depends(get_session_platform)
) -> dict:
    link_id = stock_match_service.parse_token(token) if len(token) <= 120 else None
    if link_id is None:
        raise HTTPException(404, "not_found")
    out = await stock_match_service.public_listing(session, link_id)
    if out is None:
        raise HTTPException(404, "not_found")
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return out


# ---------------- media (no auth header: HMAC-signed, expiring URL) ----------------


@media_router.get("/{dealer_part}/{file_part}")
async def get_media(
    dealer_part: str,
    file_part: str,
    exp: int = Query(...),
    sig: str = Query(..., max_length=64),
) -> Response:
    key = f"{dealer_part}/{file_part}"
    if not media.KEY_RE.match(key) or not media.verify(key, exp, sig):
        raise HTTPException(403, "bad_signature")
    data = media.get_storage().get(key)
    if data is None:
        raise HTTPException(404, "not_found")
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, max-age=3000",
            "X-Content-Type-Options": "nosniff",
        },
    )
