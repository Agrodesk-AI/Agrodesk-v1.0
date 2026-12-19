"""Automatically share relevant used stock with leads who have WhatsApp consent."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Customer, Dealer, Lead, LeadStockLink, OutboxItem, UsedStock
from app.services import inbox_service, outbox_service, stock_match_service

_CAP = 3
_WEEK = timedelta(days=7)
_PREFIX = "dada:"
_BODY = {
    "en": "A used {item} matches your tractor enquiry. View the listing: {url}",
    "hi": "आपकी ट्रैक्टर पूछताछ से मेल खाता एक इस्तेमाल किया हुआ {item} मिला है। विवरण देखें: {url}",
    "mr": "तुमच्या ट्रॅक्टर चौकशीशी जुळणारे वापरलेले {item} उपलब्ध आहे. माहिती पाहा: {url}",
}


async def _lock(session: AsyncSession, dealer_id: UUID) -> None:
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:scope, 0))"),
        {"scope": f"dada-stock:{dealer_id}"},
    )


async def _count_this_week(
    session: AsyncSession, dealer_id: UUID, lead_id: UUID, now: datetime, *, include_pending: bool
) -> int:
    relevant = and_(OutboxItem.status == "sent", OutboxItem.updated_at >= now - _WEEK)
    if include_pending:
        relevant = or_(relevant, OutboxItem.status == "pending")
    count = await session.scalar(
        select(func.count())
        .select_from(OutboxItem)
        .where(
            OutboxItem.dealer_id == dealer_id,
            OutboxItem.lead_id == lead_id,
            OutboxItem.idempotency_key.startswith(_PREFIX),
            relevant,
        )
    )
    return count or 0


def _matches(lead: Lead, stock: UsedStock) -> bool:
    if not (lead.model_interest or "").strip():
        return False
    result = stock_match_service.match(lead, stock)
    # Price fit alone is insufficient for an automatic stock recommendation.
    return result is not None and any(
        reason in {"hp", "hp_near", "brand", "model"} for reason in result.reasons
    )


async def queue_matches(session: AsyncSession, stock: UsedStock) -> int:
    if not settings.dada_enabled or stock.status != "available":
        return 0
    dealer = await session.get(Dealer, stock.dealer_id)
    if dealer is None or dealer.status != "active" or not dealer.agent_enabled:
        return 0
    await _lock(session, stock.dealer_id)
    now = datetime.now(UTC)
    matches = (
        await session.execute(
            select(Lead, Customer)
            .join(Customer, Customer.id == Lead.customer_id)
            .where(
                Lead.dealer_id == stock.dealer_id,
                Customer.dealer_id == stock.dealer_id,
                Lead.stage.notin_(stock_match_service.CLOSED_STAGES),
                Lead.model_interest.is_not(None),
                Customer.consent_whatsapp.is_(True),
                Customer.opted_out_at.is_(None),
            )
            .order_by(Lead.id)
        )
    ).all()
    queued = 0
    for lead, customer in matches:
        if not _matches(lead, stock):
            continue
        key = f"{_PREFIX}{lead.id}:{stock.id}"
        prior = await session.scalar(
            select(OutboxItem.id).where(
                OutboxItem.dealer_id == stock.dealer_id, OutboxItem.idempotency_key == key
            )
        )
        if (
            prior
            or await _count_this_week(session, stock.dealer_id, lead.id, now, include_pending=True)
            >= _CAP
        ):
            continue
        link = await session.scalar(
            select(LeadStockLink).where(
                LeadStockLink.dealer_id == stock.dealer_id,
                LeadStockLink.lead_id == lead.id,
                LeadStockLink.stock_id == stock.id,
            )
        )
        if link and (link.status == "not_interested" or link.revoked_at is not None):
            continue

        conversation = await inbox_service._conversation(session, customer.id)
        within_window = inbox_service.window(conversation, now)[0]
        if not within_window and not settings.dada_stock_template:
            continue
        link = link or await stock_match_service._link(session, lead, stock, "shared")
        language = customer.language if customer.language in _BODY else "en"
        details = {
            "item": stock_match_service.stock_label(stock),
            "url": stock_match_service.share_url(link, language),
        }
        payload: dict[str, object] = {
            "from_phone": dealer.whatsapp_number or "",
            "to_phone": customer.phone,
            "dada_stock_id": str(stock.id),
            "dada_link_id": str(link.id),
        }
        if within_window:
            kind = "wa_session"
            payload.update(body=_BODY[language].format(**details))
        else:
            kind = "wa_template"
            payload.update(
                template_name=settings.dada_stock_template, language=language, template_vars=details
            )
        await outbox_service.enqueue(
            session,
            dealer_id=stock.dealer_id,
            customer_id=customer.id,
            lead_id=lead.id,
            kind=kind,
            payload=payload,
            idempotency_key=key,
        )
        if link.status != "interested":
            link.status = "shared"
        link.shared_at = now
        link.share_count += 1
        queued += 1
    return queued


async def delivery_rejection(
    session: AsyncSession, row: OutboxItem, customer: Customer, now: datetime
) -> str | None:
    await _lock(session, row.dealer_id)
    dealer = await session.get(Dealer, row.dealer_id)
    if (
        not settings.dada_enabled
        or dealer is None
        or dealer.status != "active"
        or not dealer.agent_enabled
    ):
        return "dada_disabled"
    if (
        row.kind == "wa_template"
        and row.payload.get("template_name") != settings.dada_stock_template
    ):
        return "dada_template_unavailable"
    if not customer.consent_whatsapp or customer.opted_out_at is not None:
        return "no_whatsapp_consent"
    if row.lead_id is None:
        return "dada_match_unavailable"
    lead = await session.scalar(
        select(Lead).where(
            Lead.id == row.lead_id, Lead.dealer_id == row.dealer_id, Lead.customer_id == customer.id
        )
    )
    stock = await session.scalar(
        select(UsedStock).where(
            UsedStock.id == UUID(row.payload["dada_stock_id"]), UsedStock.dealer_id == row.dealer_id
        )
    )
    link = await session.scalar(
        select(LeadStockLink).where(
            LeadStockLink.id == UUID(row.payload["dada_link_id"]),
            LeadStockLink.dealer_id == row.dealer_id,
        )
    )
    if (
        lead is None
        or lead.stage in stock_match_service.CLOSED_STAGES
        or stock is None
        or stock.status != "available"
        or not _matches(lead, stock)
        or link is None
        or link.lead_id != lead.id
        or link.stock_id != stock.id
        or link.status == "not_interested"
        or link.revoked_at is not None
    ):
        return "dada_match_unavailable"
    if await _count_this_week(session, row.dealer_id, lead.id, now, include_pending=False) >= _CAP:
        return "dada_weekly_cap"
    return None
