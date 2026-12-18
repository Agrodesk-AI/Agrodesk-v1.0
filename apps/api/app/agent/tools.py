"""Mitra's tool allow-list. The graph gets a Toolbox, nothing else.

`dealer_id` is fixed when the Toolbox is built (from the inbound message row), so the LLM can
never choose or change the tenant. Every query additionally runs under that dealer's RLS context.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Customer, Dealer, Lead, LeadEvent, Task, UsedStock, User
from app.services import kb_service, outbox_service
from app.services.stock_match_service import fmt_inr
from app.services.stock_match_service import match as stock_match

ALLOWED_TOOLS = (
    "retrieve_kb",
    "score_lead",
    "create_task",
    "update_lead",
    "send_message_intent",
    "suggest_stock",
)

MAX_STOCK_SUGGESTIONS = 3

_STOCK_HEADER = {
    "en": "\n\n📋 We have used tractors that may interest you:",
    "hi": "\n\n📋 हमारे पास पुराने ट्रैक्टर हैं जो आपको पसंद आ सकते हैं:",
    "mr": "\n\n📋 आमच्याकडे जुने ट्रॅक्टर आहेत जे तुम्हाला आवडू शकतात:",
}
_STOCK_LINE = "• {brand} {model} ({year}) — {hp} HP — {price}"


def score_lead(*, wants_visit: bool, buying_timeline: str, current: str | None) -> str | None:
    """Scoring is a rule, not a model opinion."""
    if wants_visit or buying_timeline == "now":
        return "hot"
    if buying_timeline == "month":
        return "warm"
    return current


class Toolbox:
    def __init__(self, session: AsyncSession, *, dealer: Dealer, customer: Customer) -> None:
        self._s = session
        self.dealer_id: UUID = dealer.id
        self._dealer = dealer
        self._customer = customer

    async def retrieve_kb(self, query: str, k: int = 4) -> list[dict]:
        return await kb_service.search(self._s, query=query, k=k)

    async def _owner_id(self) -> UUID | None:
        return await self._s.scalar(
            select(User.id)
            .where(User.dealer_id == self.dealer_id, User.role == "owner")
            .order_by(User.created_at.asc())
            .limit(1)
        )

    async def ensure_lead(self) -> Lead:
        """Latest open lead for this customer, or a new WhatsApp-originated one."""
        lead = await self._s.scalar(
            select(Lead)
            .where(
                Lead.dealer_id == self.dealer_id,
                Lead.customer_id == self._customer.id,
                Lead.stage.notin_(("won", "lost")),
            )
            .order_by(Lead.created_at.desc())
            .limit(1)
        )
        if lead is not None:
            return lead
        now = datetime.now(UTC)
        lead = Lead(
            dealer_id=self.dealer_id,
            customer_id=self._customer.id,
            source="other",
            stage="new",
            owner_user_id=await self._owner_id(),
            next_action_at=now,
            created_via="whatsapp",
        )
        self._s.add(lead)
        await self._s.flush()
        self._s.add(
            LeadEvent(
                dealer_id=self.dealer_id,
                lead_id=lead.id,
                type="created",
                payload={"via": "mitra", "customer_id": str(self._customer.id)},
                actor_type="agent",
                occurred_at=now,
            )
        )
        await self._s.flush()
        return lead

    async def update_lead(
        self, lead: Lead, *, model_interest: str | None, score: str | None
    ) -> None:
        changed: dict = {}
        if model_interest and model_interest != lead.model_interest:
            lead.model_interest = model_interest[:200]
            changed["model_interest"] = lead.model_interest
        if score and score != lead.score:
            lead.score = score
            changed["score"] = score
        if changed:
            self._s.add(
                LeadEvent(
                    dealer_id=self.dealer_id,
                    lead_id=lead.id,
                    type="note",
                    payload={"kind": "agent_update", "changed": changed},
                    actor_type="agent",
                    occurred_at=datetime.now(UTC),
                )
            )
        await self._s.flush()

    async def create_task(self, lead: Lead, *, reason: str) -> Task | None:
        """Human follow-up task (one open handoff task per lead)."""
        if lead.owner_user_id is None:
            return None
        existing = await self._s.scalar(
            select(Task).where(
                Task.lead_id == lead.id, Task.type == "agent_handoff", Task.status == "pending"
            )
        )
        if existing is not None:
            return existing
        task = Task(
            dealer_id=self.dealer_id,
            lead_id=lead.id,
            user_id=lead.owner_user_id,
            due_at=datetime.now(UTC),
            type="agent_handoff",
            status="pending",
        )
        self._s.add(task)
        self._s.add(
            LeadEvent(
                dealer_id=self.dealer_id,
                lead_id=lead.id,
                type="note",
                payload={"kind": "agent_handoff", "reason": reason},
                actor_type="agent",
                occurred_at=datetime.now(UTC),
            )
        )
        await self._s.flush()
        return task

    async def notify_handoff(self, lead: Lead, *, reason: str, message_id: str) -> None:
        """Send a WhatsApp ping to the lead owner when Mitra hands off."""
        if lead.owner_user_id is None or not settings.platform_whatsapp_number:
            return
        owner = await self._s.scalar(select(User).where(User.id == lead.owner_user_id))
        if owner is None or not owner.active:
            return
        lang = self._dealer.default_language or "en"
        await outbox_service.enqueue_to_user(
            self._s,
            dealer_id=self.dealer_id,
            user_id=owner.id,
            template_name="staff_handoff_ping_v1",
            template_vars={
                "name": owner.name,
                "customer": self._customer.name or self._customer.phone,
                "reason": reason,
                "language": lang,
            },
            idempotency_key=f"handoff_ping:{message_id}",
            from_phone=settings.platform_whatsapp_number,
        )

    async def suggest_stock(self, lead: Lead) -> str | None:
        """Return a formatted stock suggestion block if matching items exist."""
        available = (
            await self._s.scalars(
                select(UsedStock).where(
                    UsedStock.dealer_id == self.dealer_id,
                    UsedStock.status == "available",
                )
            )
        ).all()
        scored = []
        for item in available:
            m = stock_match(lead, item)
            if m is not None:
                scored.append((m.score, item))
        if not scored:
            return None
        scored.sort(key=lambda t: -t[0])
        lang = self._customer.language or self._dealer.default_language or "en"
        header = _STOCK_HEADER.get(lang, _STOCK_HEADER["en"])
        lines = [header]
        for _, item in scored[:MAX_STOCK_SUGGESTIONS]:
            lines.append(
                _STOCK_LINE.format(
                    brand=item.brand,
                    model=item.model,
                    year=item.year or "—",
                    hp=item.hp or "—",
                    price=fmt_inr(item.asking_price),
                )
            )
        return "\n".join(lines)

    async def send_message_intent(self, lead: Lead, *, body: str, idempotency_key: str) -> None:
        """Queue a reply through the outbox (which enforces opt-out + 24h window)."""
        await outbox_service.enqueue(
            self._s,
            dealer_id=self.dealer_id,
            customer_id=self._customer.id,
            lead_id=lead.id,
            kind="wa_session",
            payload={
                "body": body,
                "from_phone": self._dealer.whatsapp_number or "",
                "to_phone": self._customer.phone,
            },
            idempotency_key=idempotency_key,
        )
