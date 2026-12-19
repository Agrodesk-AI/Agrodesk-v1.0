"""Riva handoff inbox: WhatsApp threads for staff, human takeover / resume, staff replies.

Ownership lives on the customer's latest open lead (`leads.needs_human`), the same lead Riva
reads in `load_context`. While it is true Riva records `skipped/human_owned` and stays silent.
Staff replies go through the outbox like Riva's, so opt-out and the 24 h window are enforced
in one place; the API also checks both up front so staff get an immediate, clear error.

Authorship of outbound messages is read from the idempotency key the outbox copies onto the
message row: `agent:<message_id>` = Riva, `staff:<user_id>:<client_key>` = a staff member.
"""

from __future__ import annotations

import uuid as _uuid
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import media
from app.core.config import settings
from app.models import (
    AgentRun,
    Conversation,
    Customer,
    Dealer,
    Lead,
    LeadEvent,
    Message,
    OutboxItem,
    Task,
    User,
)
from app.services import outbox_service

CLOSED_STAGES = ("won", "lost")
THREAD_LIMIT = 60


class InboxError(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


# ---------------- helpers ----------------


def author_of(m: Message) -> tuple[str, UUID | None]:
    if m.direction == "inbound":
        return "customer", None
    key = m.idempotency_key or ""
    if key.startswith("agent:"):
        return "riva", None
    if key.startswith("staff:"):
        try:
            return "staff", UUID(key.split(":")[1])
        except (IndexError, ValueError):
            return "staff", None
    return "system", None


def window(conv: Conversation | None, now: datetime) -> tuple[bool, datetime | None]:
    if conv is None or conv.last_customer_message_at is None:
        return False, None
    closes = conv.last_customer_message_at + timedelta(hours=settings.whatsapp_session_window_hours)
    return closes > now, closes


async def open_lead(s: AsyncSession, customer_id: UUID) -> Lead | None:
    """Same rule as Riva's `ensure_lead`: the customer's latest open lead."""
    return await s.scalar(
        select(Lead)
        .where(Lead.customer_id == customer_id, Lead.stage.notin_(CLOSED_STAGES))
        .order_by(Lead.created_at.desc())
        .limit(1)
    )


async def _conversation(s: AsyncSession, customer_id: UUID) -> Conversation | None:
    return await s.scalar(
        select(Conversation).where(
            Conversation.customer_id == customer_id, Conversation.channel == "whatsapp"
        )
    )


def _media_kind(m: Message) -> str | None:
    """Rows from before media_kind existed only carry media_url; label them generically."""
    if m.media_kind:
        return m.media_kind
    return "unknown" if m.media_url else None


def _text(m: Message) -> str:
    if m.content or m.transcript:
        return m.content or m.transcript or ""
    if m.template_name:
        return f"[{m.template_name}]"
    return ""  # media: the client renders a labelled chip from media_kind


def _run_brief(r: AgentRun | None) -> dict | None:
    if r is None:
        return None
    return {"outcome": r.outcome, "reason": r.reason, "at": r.created_at}


def _run_full(r: AgentRun) -> dict:
    return {
        "outcome": r.outcome,
        "reason": r.reason,
        "intent": r.intent,
        "model": r.model,
        "prompt_version": r.prompt_version,
        "trace": list(r.trace or []),
        "tokens_in": r.tokens_in,
        "tokens_out": r.tokens_out,
        "cost_usd": float(r.cost_usd or 0),
        "latency_ms": r.latency_ms,
        "at": r.created_at,
    }


async def _event(s: AsyncSession, lead: Lead, kind: str, user_id: UUID, now: datetime, **extra):
    s.add(
        LeadEvent(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            type="note",
            payload={"kind": kind, **extra},
            actor_type="user",
            actor_id=user_id,
            occurred_at=now,
        )
    )


async def _close_handoff_tasks(
    s: AsyncSession, lead: Lead, *, status: str, outcome: str | None, now: datetime
) -> None:
    await s.execute(
        update(Task)
        .where(Task.lead_id == lead.id, Task.type == "agent_handoff", Task.status == "pending")
        .values(status=status, outcome=outcome, completed_at=now)
    )


# ---------------- reads ----------------


async def needs_human_count(s: AsyncSession) -> int:
    return (
        await s.scalar(
            select(func.count(func.distinct(Lead.customer_id))).where(
                Lead.needs_human.is_(True), Lead.stage.notin_(CLOSED_STAGES)
            )
        )
        or 0
    )


async def list_threads(s: AsyncSession, *, view: str, limit: int = 50) -> list[dict]:
    now = datetime.now(UTC)
    q = (
        select(Conversation, Customer)
        .join(Customer, Customer.id == Conversation.customer_id)
        .where(Conversation.channel == "whatsapp")
    )
    if view == "needs_human":
        flagged = select(Lead.customer_id).where(
            Lead.needs_human.is_(True), Lead.stage.notin_(CLOSED_STAGES)
        )
        q = q.where(Conversation.customer_id.in_(flagged))
    rows = (
        await s.execute(q.order_by(Conversation.last_message_at.desc().nulls_last()).limit(limit))
    ).all()
    if not rows:
        return []
    conv_ids = [c.id for c, _ in rows]
    cust_ids = [c.customer_id for c, _ in rows]

    last_msgs = {
        m.conversation_id: m
        for m in (
            await s.scalars(
                select(Message)
                .where(Message.conversation_id.in_(conv_ids))
                .distinct(Message.conversation_id)
                .order_by(Message.conversation_id, Message.occurred_at.desc())
            )
        ).all()
    }
    leads: dict[UUID, Lead] = {}
    for lead in (
        await s.scalars(
            select(Lead)
            .where(Lead.customer_id.in_(cust_ids), Lead.stage.notin_(CLOSED_STAGES))
            .order_by(Lead.created_at.desc())
        )
    ).all():
        leads.setdefault(lead.customer_id, lead)
    runs = {
        r.customer_id: r
        for r in (
            await s.scalars(
                select(AgentRun)
                .where(AgentRun.customer_id.in_(cust_ids))
                .distinct(AgentRun.customer_id)
                .order_by(AgentRun.customer_id, AgentRun.created_at.desc())
            )
        ).all()
    }
    handoffs = {
        r.customer_id: r
        for r in (
            await s.scalars(
                select(AgentRun)
                .where(AgentRun.customer_id.in_(cust_ids), AgentRun.outcome == "handoff")
                .distinct(AgentRun.customer_id)
                .order_by(AgentRun.customer_id, AgentRun.created_at.desc())
            )
        ).all()
    }

    # resolve owner names for assigned-to display
    owner_ids = {ld.owner_user_id for ld in leads.values() if ld.owner_user_id}
    owner_names: dict[UUID, str] = {}
    if owner_ids:
        for u in (await s.scalars(select(User).where(User.id.in_(owner_ids)))).all():
            owner_names[u.id] = u.name

    out = []
    for conv, cust in rows:
        lead = leads.get(cust.id)
        m = last_msgs.get(conv.id)
        is_open, closes = window(conv, now)
        out.append(
            {
                "customer_id": cust.id,
                "customer_name": cust.name,
                "phone": cust.phone,
                "opted_out": cust.opted_out_at is not None,
                "lead_id": lead.id if lead else None,
                "lead_stage": lead.stage if lead else None,
                "needs_human": bool(lead and lead.needs_human),
                "owner_user_id": lead.owner_user_id if lead else None,
                "owner_user_name": owner_names.get(lead.owner_user_id)
                if lead and lead.owner_user_id
                else None,
                "last_message": {
                    "author": author_of(m)[0],
                    "text": _text(m)[:200],
                    "media_kind": _media_kind(m),
                    "at": m.occurred_at,
                }
                if m
                else None,
                "last_run": _run_brief(runs.get(cust.id)),
                "handoff_reason": handoffs[cust.id].reason if cust.id in handoffs else None,
                "window_open": is_open,
                "window_closes_at": closes,
            }
        )
    if view == "needs_human":  # longest-waiting customer first
        out.sort(key=lambda t: t["last_message"]["at"] if t["last_message"] else now)
    return out


async def get_thread(s: AsyncSession, customer_id: UUID) -> dict:
    now = datetime.now(UTC)
    cust = await s.scalar(select(Customer).where(Customer.id == customer_id))
    if cust is None:
        raise InboxError(404, "not_found")
    conv = await _conversation(s, customer_id)
    lead = await open_lead(s, customer_id)
    dealer = await s.scalar(select(Dealer).where(Dealer.id == cust.dealer_id))

    msgs: list[Message] = []
    if conv is not None:
        msgs = list(
            reversed(
                (
                    await s.scalars(
                        select(Message)
                        .where(Message.conversation_id == conv.id)
                        .order_by(Message.occurred_at.desc())
                        .limit(THREAD_LIMIT)
                    )
                ).all()
            )
        )
    runs = (
        {
            r.trigger_message_id: r
            for r in (
                await s.scalars(
                    select(AgentRun).where(AgentRun.trigger_message_id.in_([m.id for m in msgs]))
                )
            ).all()
        }
        if msgs
        else {}
    )

    # Replies not yet on the wire (queued, retrying or refused by the outbox).
    pending = (
        await s.scalars(
            select(OutboxItem)
            .where(
                OutboxItem.customer_id == customer_id,
                OutboxItem.kind.in_(("wa_session", "wa_template", "wa_image")),
                OutboxItem.message_id.is_(None),
                OutboxItem.created_at > now - timedelta(days=7),
            )
            .order_by(OutboxItem.created_at.asc())
        )
    ).all()

    staff_ids = {a[1] for a in (author_of(m) for m in msgs) if a[1]}
    staff_ids |= {_key_user(o.idempotency_key) for o in pending} - {None}
    names = (
        {u.id: u.name for u in (await s.scalars(select(User).where(User.id.in_(staff_ids)))).all()}
        if staff_ids
        else {}
    )

    items = []
    for m in msgs:
        author, uid = author_of(m)
        items.append(
            {
                "id": m.id,
                "kind": "message",
                "author": author,
                "staff_name": names.get(uid) if uid else None,
                "text": _text(m),
                "media_url": (
                    media.refreshed_url(m.media_url, m.dealer_id)
                    if m.direction == "outbound"
                    else m.media_url
                ),
                "transcript": m.transcript,
                "media_kind": _media_kind(m),
                "status": m.status,
                "at": m.occurred_at,
                "run": _run_full(runs[m.id]) if m.id in runs else None,
            }
        )
    for o in pending:
        uid = _key_user(o.idempotency_key)
        items.append(
            {
                "id": o.id,
                "kind": "outbox",
                "author": "riva" if o.idempotency_key.startswith("agent:") else "staff",
                "staff_name": names.get(uid) if uid else None,
                "text": (o.payload or {}).get("body", ""),
                "media_kind": None,
                "status": "queued" if o.status in ("pending", "failed") else o.status,
                "error": o.last_error,
                "at": o.created_at,
                "run": None,
            }
        )
    items.sort(key=lambda i: i["at"])

    # resolve assigned staff name
    owner_name = None
    if lead and lead.owner_user_id:
        owner = await s.scalar(select(User).where(User.id == lead.owner_user_id))
        if owner:
            owner_name = owner.name

    is_open, closes = window(conv, now)
    return {
        "customer_id": cust.id,
        "customer_name": cust.name,
        "phone": cust.phone,
        "language": cust.language,
        "opted_out": cust.opted_out_at is not None,
        "consent_whatsapp": cust.consent_whatsapp,
        "lead_id": lead.id if lead else None,
        "lead_stage": lead.stage if lead else None,
        "needs_human": bool(lead and lead.needs_human),
        "agent_enabled": bool(settings.agent_enabled and dealer and dealer.agent_enabled),
        "owner_user_id": lead.owner_user_id if lead else None,
        "owner_user_name": owner_name,
        "window_open": is_open,
        "window_closes_at": closes,
        "items": items,
    }


def _key_user(key: str | None) -> UUID | None:
    if not key or not key.startswith("staff:"):
        return None
    try:
        return UUID(key.split(":")[1])
    except (IndexError, ValueError):
        return None


# ---------------- writes ----------------


async def take_over(s: AsyncSession, customer_id: UUID, *, user_id: UUID) -> Lead:
    lead = await open_lead(s, customer_id)
    if lead is None:
        raise InboxError(409, "no_open_lead")
    if not lead.needs_human:
        lead.needs_human = True
        await _event(s, lead, "human_takeover", user_id, datetime.now(UTC))
    await s.flush()
    return lead


async def resume_agent(s: AsyncSession, customer_id: UUID, *, user_id: UUID) -> Lead:
    lead = await open_lead(s, customer_id)
    if lead is None:
        raise InboxError(409, "no_open_lead")
    now = datetime.now(UTC)
    if lead.needs_human:
        lead.needs_human = False
        await _event(s, lead, "agent_resumed", user_id, now)
    # Handing back means the open handoff is no longer a to-do for a human.
    await _close_handoff_tasks(s, lead, status="skipped", outcome=None, now=now)
    await s.flush()
    return lead


async def assign(s: AsyncSession, customer_id: UUID, *, assignee_id: UUID, actor_id: UUID) -> Lead:
    """Assign a staff member to this customer's chat thread (owner only)."""
    lead = await open_lead(s, customer_id)
    if lead is None:
        raise InboxError(409, "no_open_lead")
    assignee = await s.scalar(select(User).where(User.id == assignee_id))
    if assignee is None or not assignee.active:
        raise InboxError(404, "user_not_found")
    if assignee.role not in ("owner", "sales"):
        raise InboxError(422, "user_not_inbox_role")
    now = datetime.now(UTC)
    lead.owner_user_id = assignee_id
    await _event(s, lead, "chat_assigned", actor_id, now, assigned_to=str(assignee_id))
    # reassign open handoff tasks to the new owner
    await s.execute(
        update(Task)
        .where(Task.lead_id == lead.id, Task.type == "agent_handoff", Task.status == "pending")
        .values(user_id=assignee_id)
    )
    await s.flush()
    return lead


async def reply(
    s: AsyncSession, customer_id: UUID, *, user_id: UUID, body: str, client_key: str
) -> OutboxItem:
    key = f"staff:{user_id}:{client_key}"
    existing = await s.scalar(select(OutboxItem).where(OutboxItem.idempotency_key == key))
    if existing is not None:  # offline queue retried the same send
        return existing

    cust = await s.scalar(select(Customer).where(Customer.id == customer_id))
    if cust is None:
        raise InboxError(404, "not_found")
    if cust.opted_out_at is not None:
        raise InboxError(409, "opted_out")
    conv = await _conversation(s, customer_id)
    now = datetime.now(UTC)
    if not window(conv, now)[0]:
        raise InboxError(409, "outside_session_window")
    dealer = await s.scalar(select(Dealer).where(Dealer.id == cust.dealer_id))

    lead = await open_lead(s, customer_id)
    if lead is not None:
        # A human answering owns the chat: Riva must not talk over them.
        if not lead.needs_human:
            lead.needs_human = True
            await _event(s, lead, "human_takeover", user_id, now, via="reply")
        await _close_handoff_tasks(s, lead, status="done", outcome="other", now=now)

    row = await outbox_service.enqueue(
        s,
        dealer_id=cust.dealer_id,
        customer_id=cust.id,
        lead_id=lead.id if lead else None,
        kind="wa_session",
        payload={
            "body": body,
            "from_phone": (dealer.whatsapp_number if dealer else None) or "",
            "to_phone": cust.phone,
        },
        idempotency_key=key,
    )
    await s.flush()
    return row


async def reply_media(
    s: AsyncSession,
    customer_id: UUID,
    *,
    user_id: UUID,
    raw_image: bytes,
    caption: str,
    client_key: str,
) -> OutboxItem:
    """Send a photo reply to a customer's WhatsApp thread."""
    key = f"img:{user_id}:{client_key}"
    existing = await s.scalar(select(OutboxItem).where(OutboxItem.idempotency_key == key))
    if existing is not None:
        return existing

    cust = await s.scalar(select(Customer).where(Customer.id == customer_id))
    if cust is None:
        raise InboxError(404, "not_found")
    if cust.opted_out_at is not None:
        raise InboxError(409, "opted_out")
    conv = await _conversation(s, customer_id)
    now = datetime.now(UTC)
    if not window(conv, now)[0]:
        raise InboxError(409, "outside_session_window")
    dealer = await s.scalar(select(Dealer).where(Dealer.id == cust.dealer_id))

    # clean + store image
    img = media.clean_image(raw_image)
    storage_key = f"{cust.dealer_id}/{_uuid.uuid4()}.jpg"
    media.get_storage().put(storage_key, img.data)

    lead = await open_lead(s, customer_id)
    if lead is not None:
        if not lead.needs_human:
            lead.needs_human = True
            await _event(s, lead, "human_takeover", user_id, now, via="reply_media")
        await _close_handoff_tasks(s, lead, status="done", outcome="other", now=now)

    row = await outbox_service.enqueue(
        s,
        dealer_id=cust.dealer_id,
        customer_id=cust.id,
        lead_id=lead.id if lead else None,
        kind="wa_image",
        payload={
            "storage_key": storage_key,
            "caption": caption,
            "from_phone": (dealer.whatsapp_number if dealer else None) or "",
            "to_phone": cust.phone,
        },
        idempotency_key=key,
    )
    await s.flush()
    return row


# Template name for staff follow-ups outside the 24h window.
FOLLOWUP_TEMPLATE = "staff_followup_v1"

# Template body per language (sent as wa_session when inside window, wa_template when outside).
_FOLLOWUP_BODY = {
    "en": "Hi {name}, {dealer} here. {message}",
    "hi": "नमस्ते {name}, {dealer} यहाँ से। {message}",
    "mr": "नमस्कार {name}, {dealer} इथून। {message}",
}


async def reply_template(
    s: AsyncSession, customer_id: UUID, *, user_id: UUID, body: str, client_key: str
) -> OutboxItem:
    """Send a template message to reach a customer outside the 24h session window."""
    key = f"tpl:{user_id}:{client_key}"
    existing = await s.scalar(select(OutboxItem).where(OutboxItem.idempotency_key == key))
    if existing is not None:
        return existing

    cust = await s.scalar(select(Customer).where(Customer.id == customer_id))
    if cust is None:
        raise InboxError(404, "not_found")
    if cust.opted_out_at is not None:
        raise InboxError(409, "opted_out")
    if not cust.consent_whatsapp:
        raise InboxError(409, "no_whatsapp_consent")

    dealer = await s.scalar(select(Dealer).where(Dealer.id == cust.dealer_id))
    lang = cust.language if cust.language in _FOLLOWUP_BODY else "en"

    lead = await open_lead(s, customer_id)
    now = datetime.now(UTC)
    if lead is not None:
        if not lead.needs_human:
            lead.needs_human = True
            await _event(s, lead, "human_takeover", user_id, now, via="template_reply")
        await _close_handoff_tasks(s, lead, status="done", outcome="other", now=now)

    v = {"name": cust.name, "dealer": dealer.name if dealer else "", "message": body}
    from_phone = (dealer.whatsapp_number if dealer else None) or ""
    base = {"from_phone": from_phone, "to_phone": cust.phone}

    conv = await _conversation(s, customer_id)
    in_window = window(conv, now)[0]

    if in_window:
        kind, payload = "wa_session", {**base, "body": _FOLLOWUP_BODY[lang].format(**v)}
    else:
        kind, payload = (
            "wa_template",
            {
                **base,
                "template_name": FOLLOWUP_TEMPLATE,
                "language": lang,
                "template_vars": {"name": cust.name, "dealer": dealer.name or "", "message": body},
            },
        )

    row = await outbox_service.enqueue(
        s,
        dealer_id=cust.dealer_id,
        customer_id=cust.id,
        lead_id=lead.id if lead else None,
        kind=kind,
        payload=payload,
        idempotency_key=key,
    )
    await s.flush()
    return row
