"""Rolling summary of a long WhatsApp thread.

The draft prompt only sees the last `agent_history_turns` messages. Once older turns
would fall out of that window, this module folds the oldest uncovered batch into
`conversations.summary` so names, models and intent survive a long chat without
replaying the whole transcript to the model.

The boundary is a message count, not a timestamp: `conversations.summary_message_count`
is the number of oldest messages already covered. Messages between the summary and the
verbatim window are never dropped — while fewer than `agent_summary_batch_turns` are
waiting, `load_context` includes them verbatim, so the prompt grows by at most one
batch before the next refresh.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.llm import LLMError, LLMProvider
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Conversation, Message

SUMMARY_SCHEMA = {
    "type": "object",
    "required": ["summary"],
    "properties": {"summary": {"type": "string"}},
}

SUMMARY_SYSTEM = """You keep a compact handover note for a tractor dealer's WhatsApp assistant.
Rewrite the running summary so a colleague can answer the next message without reading the old chat.
Keep names, tractor models or HP, budget, buying timeline, location, visit intent, complaints and
open questions. Do not invent facts, prices, discounts or delivery promises. Do not give advice or
write a reply. 3-6 short sentences, plain text, no markdown.

Return one JSON object and nothing else: {"summary": "..."}"""

MAX_SUMMARY_CHARS = 1600
MAX_LINE_CHARS = 500


@dataclass
class SummaryResult:
    summary: str
    summarized: int
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


def _line(message: Message) -> str:
    who = "Customer" if message.direction == "inbound" else "Mitra"
    text = (message.content or message.transcript or "").strip()
    if not text:
        text = f"[{message.media_kind or 'media'} message]"
    return f"{who}: {text[:MAX_LINE_CHARS]}"


def _prompt(existing: str | None, transcript: str) -> str:
    previous = (existing or "").strip() or "(none yet)"
    return f"""Existing summary:
{previous}

New messages, oldest first:
{transcript}

Return the updated running summary as JSON."""


async def refresh(
    session: AsyncSession,
    *,
    conversation: Conversation,
    llm: LLMProvider,
    total: int,
) -> SummaryResult | None:
    """Fold waiting older messages into the summary. `None` means nothing to do.

    `total` is the conversation's message count, counted once by the caller so the
    history window and the summary boundary agree.

    Raises `LLMError` when the provider fails or returns no usable summary; the caller
    keeps the old summary and lets the draft continue.
    """
    covered = conversation.summary_message_count or 0
    window = min(settings.agent_history_turns, total)
    pending = total - covered - window
    if pending < settings.agent_summary_batch_turns:
        return None

    rows = (
        await session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.occurred_at.asc(), Message.id.asc())
            .offset(covered)
            .limit(pending)
        )
    ).all()
    if not rows:
        return None

    transcript = "\n".join(_line(m) for m in rows)
    res = await llm.complete_json(
        model=settings.agent_model_cheap,
        system=SUMMARY_SYSTEM,
        messages=[{"role": "user", "content": _prompt(conversation.summary, transcript)}],
        schema=SUMMARY_SCHEMA,
    )
    summary = str(res.data.get("summary") or "").strip()
    if not summary:
        raise LLMError("empty_summary")

    summary = summary[:MAX_SUMMARY_CHARS]
    conversation.summary = summary
    conversation.summary_message_count = covered + len(rows)
    await session.flush()
    return SummaryResult(
        summary=summary,
        summarized=len(rows),
        tokens_in=res.tokens_in,
        tokens_out=res.tokens_out,
        cost_usd=res.cost_usd,
    )


def history_limit(*, total: int, covered: int) -> int:
    """Messages to load verbatim: the window plus anything not summarised yet."""
    return max(0, total - covered)


__all__ = ["SUMMARY_SCHEMA", "SummaryResult", "history_limit", "refresh"]
