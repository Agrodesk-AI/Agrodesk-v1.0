"""Derive a private buying-interest draft from explicit farmer messages."""

import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.farmer_chat import FarmerChatIn, FarmerChatInterest
from app.schemas.routing import Timeline
from app.services import catalogue_service, routing_service

_BUYING = re.compile(r"\b(?:buy(?:ing)?|purchase|planning to get)\b|खरीद|खरेदी", re.IGNORECASE)
_NEGATED = re.compile(
    r"\b(?:not|never|no plans|don.t|won.t)\b.{0,25}\b(?:buy|purchase|want|plan)"
    r"|(?:नहीं|नको|नाही).{0,12}(?:खरीद|खरेदी)|(?:खरीद|खरेदी).{0,18}(?:नहीं|नको|नाही)",
    re.IGNORECASE,
)
_TIMELINES: tuple[tuple[Timeline, re.Pattern[str]], ...] = (
    (
        "later",
        re.compile(r"\b(?:next year|[7-9] months?|1[0-2] months?)\b|अगले साल|पुढच्या वर्षी", re.I),
    ),
    ("3_6_months", re.compile(r"\b[4-6]\s+months?\b|[4-6]\s+महिन", re.I)),
    (
        "1_3_months",
        re.compile(
            r"\b(?:next month|[1-3]\s+months?|in a month)\b|अगले महीने|पुढच्या महिन्यात|[1-3]\s+महिन",
            re.I,
        ),
    ),
    (
        "now",
        re.compile(
            r"\b(?:today|this week|this month|right now|now|immediately)\b"
            r"|आज|इस हफ्ते|या आठवड्यात|आत्ता",
            re.I,
        ),
    ),
)
_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _timeline(text: str) -> Timeline | None:
    normalized = text.translate(_DIGITS)
    return next((label for label, pattern in _TIMELINES if pattern.search(normalized)), None)


def _words(text: str) -> str:
    return " " + " ".join(re.findall(r"[^\W_]+", text.casefold().translate(_DIGITS))) + " "


async def draft_offer(
    session: AsyncSession, farmer_id: UUID, request: FarmerChatIn
) -> FarmerChatInterest | None:
    prior = next((turn.text for turn in reversed(request.history) if turn.role == "user"), "")
    current = request.message
    context = f"{prior} {current}"
    if _NEGATED.search(context) or not _BUYING.search(context):
        return None
    recent_timeline = _timeline(current)
    if not recent_timeline and not _BUYING.search(current):
        return None
    timeline = recent_timeline or _timeline(prior)
    if timeline is None:
        return None

    # Match a named catalogue model, not just a brand, HP, or an ambiguous series number.
    matches = await catalogue_service.find_shared_models(session, context)
    words = _words(context)
    exact = [(brand, model, hp) for brand, model, hp in matches if _words(model) in words]
    if len(exact) > 1:
        exact = [match for match in exact if _words(match[0]) in words]
        exact.sort(key=lambda match: -len(match[1]))
        if len(exact) > 1 and _words(exact[1][1]) not in _words(exact[0][1]):
            return None
    if not exact:
        return None
    brand, model, hp = exact[0]
    draft = await routing_service.draft_chat_interest(
        session, farmer_id, brand=brand, model=model, hp=hp, timeline=timeline
    )
    if draft is None:
        return None
    language, text = routing_service.consent_text(request.language)
    return FarmerChatInterest(
        id=draft.id,
        model=f"{brand} {model}",
        timeline=timeline,
        consent_text=text,
        consent_version=routing_service.CONSENT_VERSION,
        consent_language=language,
    )
