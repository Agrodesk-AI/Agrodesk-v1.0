"""Used stock <-> leads: deterministic matching, WhatsApp share, public listing links.

Matching is a rule, not a model opinion (same stance as Mitra's lead scoring):
- HP: lead.hp_wanted, else the first "<n> HP" in model_interest. Both known and > 10 HP
  apart excludes the item; <= 5 apart scores higher than <= 10.
- Budget: lead.budget_max. Asking price above budget + 10 % excludes the item.
- Words: brand / model words from model_interest ("575", "mahindra") add score.
Only open leads (not won/lost) and available stock are matched. Anything staff already did
for a pair (lead_stock_links) is always shown, even if the rules no longer match.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import media
from app.core.config import settings
from app.models import (
    Customer,
    Dealer,
    Lead,
    LeadEvent,
    LeadStockLink,
    OutboxItem,
    StockPhoto,
    Task,
    UsedStock,
)
from app.services import inbox_service, outbox_service
from app.services.service_job_service import ServiceError

CLOSED_STAGES = ("won", "lost")
LINK_STATUSES = ("interested", "not_interested")
_HP_RE = re.compile(r"(\d{2,3})\s*(?:hp|एचपी)", re.IGNORECASE)
_WORD_RE = re.compile(r"[a-z0-9]+")
_STOP = {"hp", "tractor", "tractors", "used", "old", "new", "second", "hand", "the", "and", "for"}
SHARE_TEMPLATE = "used_stock_share_v1"


# ---------------- matching ----------------


def hp_of(lead: Lead) -> int | None:
    if lead.hp_wanted:
        return lead.hp_wanted
    m = _HP_RE.search(lead.model_interest or "")
    return int(m.group(1)) if m else None


def _words(text: str | None) -> set[str]:
    return {w for w in _WORD_RE.findall((text or "").lower()) if len(w) >= 2 and w not in _STOP}


@dataclass
class Match:
    score: int
    reasons: list[str] = field(default_factory=list)


def match(lead: Lead, stock: UsedStock) -> Match | None:
    m = Match(0)
    want_hp = hp_of(lead)
    if want_hp and stock.hp:
        diff = abs(want_hp - stock.hp)
        if diff > 10:
            return None
        m.score += 3 if diff <= 5 else 1
        m.reasons.append("hp" if diff <= 5 else "hp_near")
    if lead.budget_max:
        budget = Decimal(lead.budget_max)
        if stock.asking_price > budget * Decimal("1.10"):
            return None
        m.score += 2 if stock.asking_price <= budget else 1
        m.reasons.append("budget" if stock.asking_price <= budget else "budget_near")
    words = _words(lead.model_interest)
    if words:
        brand = _words(stock.brand)
        model = _words(stock.model) - brand
        if words & brand:
            m.score += 2
            m.reasons.append("brand")
        if words & model:
            m.score += 2
            m.reasons.append("model")
    return m if m.score > 0 else None


async def _open_leads(s: AsyncSession) -> list[tuple[Lead, Customer]]:
    rows = await s.execute(
        select(Lead, Customer)
        .join(Customer, Customer.id == Lead.customer_id)
        .where(Lead.stage.notin_(CLOSED_STAGES))
    )
    return list(rows.all())


async def match_counts(s: AsyncSession, stocks: list[UsedStock]) -> dict[UUID, int]:
    """Open matching leads per available item (for list badges).

    Not-interested pairs don't count.
    """
    avail = [x for x in stocks if x.status == "available"]
    if not avail:
        return {}
    leads = [ld for ld, _ in await _open_leads(s)]
    nope = {
        (r.lead_id, r.stock_id)
        for r in (
            await s.scalars(
                select(LeadStockLink).where(
                    LeadStockLink.stock_id.in_([x.id for x in avail]),
                    LeadStockLink.status == "not_interested",
                )
            )
        ).all()
    }
    return {
        x.id: sum(1 for ld in leads if (ld.id, x.id) not in nope and match(ld, x)) for x in avail
    }


def _link_out(link: LeadStockLink | None) -> dict | None:
    if link is None:
        return None
    return {
        "status": link.status,
        "shared_at": link.shared_at,
        "share_count": link.share_count,
        "view_count": link.view_count,
        "last_viewed_at": link.last_viewed_at,
        "revoked_at": link.revoked_at,
    }


async def matches_for_stock(s: AsyncSession, stock: UsedStock) -> list[dict]:
    links = {
        r.lead_id: r
        for r in (
            await s.scalars(select(LeadStockLink).where(LeadStockLink.stock_id == stock.id))
        ).all()
    }
    convs = await _windows(s)
    out = []
    for lead, cust in await _open_leads(s):
        link = links.get(lead.id)
        m = match(lead, stock) if stock.status == "available" else None
        if m is None and link is None:
            continue
        out.append(
            {
                "lead_id": lead.id,
                "customer_id": cust.id,
                "customer_name": cust.name,
                "phone": cust.phone,
                "stage": lead.stage,
                "score": lead.score,
                "model_interest": lead.model_interest,
                "hp_wanted": hp_of(lead),
                "budget_max": lead.budget_max,
                "match_score": m.score if m else 0,
                "reasons": m.reasons if m else [],
                "link": _link_out(link),
                "opted_out": cust.opted_out_at is not None,
                "window_open": convs.get(cust.id, False),
            }
        )
    rank = {"interested": 0, "shared": 1, None: 2, "not_interested": 3}
    out.sort(key=lambda r: (rank[r["link"]["status"] if r["link"] else None], -r["match_score"]))
    return out


async def matches_for_lead(s: AsyncSession, lead: Lead) -> list[dict]:
    links = {
        r.stock_id: r
        for r in (
            await s.scalars(select(LeadStockLink).where(LeadStockLink.lead_id == lead.id))
        ).all()
    }
    cond = UsedStock.status == "available"
    if links:
        cond = cond | UsedStock.id.in_(list(links))
    stocks = (await s.scalars(select(UsedStock).where(cond))).all()
    covers = await _covers(s, [x.id for x in stocks])
    out = []
    for x in stocks:
        link = links.get(x.id)
        m = match(lead, x) if x.status == "available" and lead.stage not in CLOSED_STAGES else None
        if m is None and link is None:
            continue
        out.append(
            {
                "stock_id": x.id,
                "kind": x.kind,
                "brand": x.brand,
                "model": x.model,
                "year": x.year,
                "hours": x.hours,
                "hp": x.hp,
                "asking_price": x.asking_price,
                "status": x.status,
                "cover_url": covers.get(x.id),
                "match_score": m.score if m else 0,
                "reasons": m.reasons if m else [],
                "link": _link_out(link),
            }
        )
    rank = {"interested": 0, "shared": 1, None: 2, "not_interested": 3}
    out.sort(key=lambda r: (rank[r["link"]["status"] if r["link"] else None], -r["match_score"]))
    return out


async def _covers(
    s: AsyncSession, stock_ids: list[UUID], ttl: int | None = None
) -> dict[UUID, str]:
    if not stock_ids:
        return {}
    out: dict[UUID, str] = {}
    for p in (
        await s.scalars(
            select(StockPhoto)
            .where(StockPhoto.stock_id.in_(stock_ids))
            .order_by(StockPhoto.stock_id, StockPhoto.sort, StockPhoto.created_at)
        )
    ).all():
        out.setdefault(p.stock_id, media.signed_url(p.storage_key, ttl))
    return out


async def _windows(s: AsyncSession) -> dict[UUID, bool]:
    from app.models import Conversation

    now = datetime.now(UTC)
    return {
        c.customer_id: inbox_service.window(c, now)[0]
        for c in (
            await s.scalars(select(Conversation).where(Conversation.channel == "whatsapp"))
        ).all()
    }


# ---------------- links: interest + share ----------------


async def _link(s: AsyncSession, lead: Lead, stock: UsedStock, status: str) -> LeadStockLink:
    link = await s.scalar(
        select(LeadStockLink).where(
            LeadStockLink.lead_id == lead.id, LeadStockLink.stock_id == stock.id
        )
    )
    if link is None:
        link = LeadStockLink(
            dealer_id=stock.dealer_id,
            lead_id=lead.id,
            stock_id=stock.id,
            status=status,
            share_count=0,
            view_count=0,
        )
        s.add(link)
        await s.flush()
    return link


def stock_label(x: UsedStock) -> str:
    bits = [f"{x.brand} {x.model}"]
    if x.year:
        bits.append(str(x.year))
    if x.hp:
        bits.append(f"{x.hp} HP")
    return " · ".join(bits)


async def set_interest(
    s: AsyncSession, *, lead: Lead, stock: UsedStock, status: str, user_id: UUID
) -> LeadStockLink:
    if status not in LINK_STATUSES:
        raise ServiceError("bad_status", 422)
    link = await _link(s, lead, stock, status)
    if link.status != status:
        link.status = status
    s.add(
        LeadEvent(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            type="note",
            payload={
                "kind": "stock_interest",
                "status": status,
                "stock_id": str(stock.id),
                "stock": stock_label(stock),
            },
            actor_type="user",
            actor_id=user_id,
            occurred_at=datetime.now(UTC),
        )
    )
    if status == "interested" and lead.model_interest is None:
        lead.model_interest = f"{stock.brand} {stock.model}"[:200]
    await s.flush()
    return link


def fmt_inr(v: Decimal) -> str:
    """Indian grouping: 425000 -> ₹4,25,000; 12500000 -> ₹1,25,00,000."""
    n = int(Decimal(v).quantize(Decimal(1)))
    digits = str(abs(n))
    if len(digits) > 3:
        head, groups = digits[:-3], [digits[-3:]]
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups)
    return f"₹{'-' if n < 0 else ''}{digits}"


_BODY = {
    "en": "Namaste {name}, {dealer} has a used {item} for {price}. Photos and details: {url}",
    "hi": "नमस्ते {name}, {dealer} के पास पुराना {item} {price} में है। फ़ोटो और जानकारी: {url}",
    "mr": "नमस्कार {name}, {dealer} कडे जुना {item} {price} ला आहे. फोटो आणि माहिती: {url}",
}


def share_token(link_id: UUID, exp: int) -> str:
    return f"{link_id.hex}.{exp}.{_share_sig(link_id, exp)}"


def _share_sig(link_id: UUID, exp: int) -> str:
    msg = f"stockshare:{link_id}:{exp}".encode()
    return hmac.new(settings.jwt_secret.encode(), msg, hashlib.sha256).hexdigest()[:24]


def parse_token(token: str) -> UUID | None:
    try:
        raw_id, raw_exp, sig = token.split(".")
        link_id, exp = UUID(hex=raw_id), int(raw_exp)
    except ValueError:
        return None
    if exp < int(time.time()) or not hmac.compare_digest(sig, _share_sig(link_id, exp)):
        return None
    return link_id


def share_url(link: LeadStockLink, lang: str) -> str:
    exp = int(time.time()) + settings.stock_share_ttl_days * 86400
    lang = lang if lang in _BODY else "en"
    return f"{settings.public_web_url.rstrip('/')}/s/{share_token(link.id, exp)}?l={lang}"


async def share(
    s: AsyncSession, *, lead: Lead, stock: UsedStock, user_id: UUID, client_key: str
) -> tuple[LeadStockLink, OutboxItem]:
    if stock.status != "available":
        raise ServiceError("stock_not_available", 409)
    if lead.stage in CLOSED_STAGES:
        raise ServiceError("lead_closed", 409)
    cust = await s.scalar(select(Customer).where(Customer.id == lead.customer_id))
    if cust.opted_out_at is not None:
        raise ServiceError("opted_out", 409)

    link = await _link(s, lead, stock, "shared")
    key = f"stockshare:{link.id}:{client_key}"
    existing = await s.scalar(select(OutboxItem).where(OutboxItem.idempotency_key == key))
    if existing is not None:  # retried send
        return link, existing

    conv = await inbox_service._conversation(s, cust.id)
    now = datetime.now(UTC)
    in_window = inbox_service.window(conv, now)[0]
    if not in_window and not cust.consent_whatsapp:
        raise ServiceError("no_whatsapp_consent", 409)

    dealer = await s.scalar(select(Dealer).where(Dealer.id == stock.dealer_id))
    lang = cust.language if cust.language in _BODY else "en"
    url = share_url(link, lang)
    v = {
        "name": cust.name,
        "dealer": dealer.name,
        "item": stock_label(stock),
        "price": fmt_inr(stock.asking_price),
        "url": url,
    }
    base = {"from_phone": dealer.whatsapp_number or "", "to_phone": cust.phone}
    if in_window:
        kind, payload = "wa_session", {**base, "body": _BODY[lang].format(**v)}
    else:  # outside 24 h: approved template (submit to the BSP before pilot)
        kind, payload = (
            "wa_template",
            {
                **base,
                "template_name": SHARE_TEMPLATE,
                "language": lang,
                "template_vars": {k: v[k] for k in ("name", "dealer", "item", "price", "url")},
            },
        )
    row = await outbox_service.enqueue(
        s,
        dealer_id=stock.dealer_id,
        customer_id=cust.id,
        lead_id=lead.id,
        kind=kind,
        payload=payload,
        idempotency_key=key,
    )
    if link.status != "interested":  # don't downgrade a stated interest
        link.status = "shared"
    link.shared_at = now
    link.shared_by = user_id
    link.share_count += 1
    s.add(
        LeadEvent(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            type="note",
            payload={
                "kind": "stock_shared",
                "stock_id": str(stock.id),
                "stock": stock_label(stock),
                "channel": kind,
            },
            actor_type="user",
            actor_id=user_id,
            occurred_at=now,
        )
    )
    await s.flush()
    return link, row


async def revoke(
    s: AsyncSession, *, lead: Lead, stock: UsedStock, user_id: UUID
) -> LeadStockLink:
    link = await s.scalar(
        select(LeadStockLink).where(
            LeadStockLink.lead_id == lead.id, LeadStockLink.stock_id == stock.id
        )
    )
    if link is None or link.share_count == 0:
        raise ServiceError("not_shared", 404)
    if link.revoked_at is not None:
        raise ServiceError("already_revoked", 409)
    now = datetime.now(UTC)
    link.revoked_at = now
    s.add(
        LeadEvent(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            type="note",
            payload={
                "kind": "stock_link_revoked",
                "stock_id": str(stock.id),
                "stock": stock_label(stock),
            },
            actor_type="user",
            actor_id=user_id,
            occurred_at=now,
        )
    )
    await s.flush()
    return link


# ---------------- public listing ----------------


async def public_listing(s: AsyncSession, link_id: UUID) -> dict | None:
    """Caller runs this in a platform session; we narrow to the link's dealer first."""
    from app.security.tenant import set_tenant_context

    link = await s.scalar(select(LeadStockLink).where(LeadStockLink.id == link_id))
    if link is None or link.revoked_at is not None:
        return None
    await set_tenant_context(s, dealer_id=str(link.dealer_id), is_platform_admin=False)
    stock = await s.scalar(select(UsedStock).where(UsedStock.id == link.stock_id))
    dealer = await s.scalar(select(Dealer).where(Dealer.id == link.dealer_id))
    if stock is None or dealer is None:
        return None
    now = datetime.now(UTC)
    link.view_count += 1
    link.last_viewed_at = now
    if link.first_viewed_at is None:
        link.first_viewed_at = now
        s.add(
            LeadEvent(
                dealer_id=link.dealer_id,
                lead_id=link.lead_id,
                type="note",
                payload={
                    "kind": "stock_viewed",
                    "stock_id": str(stock.id),
                    "stock": stock_label(stock),
                },
                actor_type="system",
                occurred_at=now,
            )
        )
    photos = [
        media.signed_url(p.storage_key)
        for p in (
            await s.scalars(
                select(StockPhoto)
                .where(StockPhoto.stock_id == stock.id)
                .order_by(StockPhoto.sort, StockPhoto.created_at)
            )
        ).all()
    ]
    await s.flush()
    available = stock.status in ("available", "reserved")
    return {
        # Registration no., purchase price, buyer names never leave the dealer app.
        "kind": stock.kind,
        "brand": stock.brand,
        "model": stock.model,
        "year": stock.year,
        "hours": stock.hours,
        "hp": stock.hp,
        "condition": stock.condition,
        "description": stock.description,
        "asking_price": stock.asking_price if stock.status == "available" else None,
        "status": stock.status if available else "gone",
        "photos": photos if available else photos[:1],
        "dealer_name": dealer.name,
        "dealer_city": dealer.city,
        "dealer_phone": dealer.whatsapp_number,
    }


# ---------------- public browse (all dealers, no login) ----------------


async def browse(
    s: AsyncSession,
    *,
    kind: str | None = None,
    brand: str | None = None,
    hp_min: int | None = None,
    hp_max: int | None = None,
    price_max: int | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    from sqlalchemy import func

    q = (
        select(UsedStock, Dealer.name, Dealer.city, Dealer.whatsapp_number)
        .join(Dealer, Dealer.id == UsedStock.dealer_id)
        .where(UsedStock.status == "available")
    )
    if kind:
        q = q.where(UsedStock.kind == kind)
    if brand:
        q = q.where(func.lower(UsedStock.brand) == brand.lower())
    if hp_min:
        q = q.where(UsedStock.hp >= hp_min)
    if hp_max:
        q = q.where(UsedStock.hp <= hp_max)
    if price_max is not None:
        q = q.where(UsedStock.asking_price <= price_max)

    total = await s.scalar(select(func.count()).select_from(q.subquery()))

    rows = (
        await s.execute(
            q.order_by(UsedStock.created_at.desc()).offset(offset).limit(limit)
        )
    ).all()

    stock_ids = [r[0].id for r in rows]
    covers = await _covers(s, stock_ids)

    items = []
    for stock, dealer_name, dealer_city, dealer_phone in rows:
        items.append(
            {
                "id": stock.id,
                "kind": stock.kind,
                "brand": stock.brand,
                "model": stock.model,
                "year": stock.year,
                "hours": stock.hours,
                "hp": stock.hp,
                "condition": stock.condition,
                "description": stock.description,
                "asking_price": stock.asking_price,
                "cover_url": covers.get(stock.id),
                "dealer_name": dealer_name,
                "dealer_city": dealer_city,
                "dealer_phone": dealer_phone,
            }
        )
    return {"items": items, "total": total or 0}


# ---------------- auto-match tasks ----------------

STOCK_MATCH_TASK = "stock_match"


async def _has_pending_stock_task(s: AsyncSession, lead_id: UUID) -> bool:
    return (
        await s.scalar(
            select(Task.id)
            .where(
                Task.lead_id == lead_id,
                Task.type == STOCK_MATCH_TASK,
                Task.status == "pending",
            )
            .limit(1)
        )
        is not None
    )


async def auto_tasks_for_lead(s: AsyncSession, lead: Lead) -> int:
    """Create a stock_match task if any available stock matches this new lead."""
    if lead.owner_user_id is None:
        return 0
    if not (lead.hp_wanted or lead.budget_max or lead.model_interest):
        return 0
    if await _has_pending_stock_task(s, lead.id):
        return 0
    stocks = (
        await s.scalars(
            select(UsedStock).where(
                UsedStock.dealer_id == lead.dealer_id,
                UsedStock.status == "available",
            )
        )
    ).all()
    hits = sum(1 for st in stocks if match(lead, st))
    if hits == 0:
        return 0
    s.add(
        Task(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            user_id=lead.owner_user_id,
            due_at=datetime.now(UTC),
            type=STOCK_MATCH_TASK,
        )
    )
    await s.flush()
    return hits


async def auto_tasks_for_stock(s: AsyncSession, stock: UsedStock) -> int:
    """Create stock_match tasks for open leads that match this new stock item."""
    if stock.status != "available":
        return 0
    created = 0
    for lead, _cust in await _open_leads(s):
        if lead.dealer_id != stock.dealer_id:
            continue
        if lead.owner_user_id is None:
            continue
        if match(lead, stock) is None:
            continue
        if await _has_pending_stock_task(s, lead.id):
            continue
        s.add(
            Task(
                dealer_id=lead.dealer_id,
                lead_id=lead.id,
                user_id=lead.owner_user_id,
                due_at=datetime.now(UTC),
                type=STOCK_MATCH_TASK,
            )
        )
        created += 1
    if created:
        await s.flush()
    return created
