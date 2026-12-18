"""Answer farmer questions with official scheme guidance or shared knowledge."""

import json
import re

from packages.llm import LLMError, get_llm_provider
from pydantic import HttpUrl, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.guards import injection_reason, output_violation
from app.agent.kisan_mitra_v1 import REPLY_SCHEMA, system_prompt
from app.core.config import settings
from app.models import Farmer
from app.schemas.farmer_chat import FarmerChatIn, FarmerChatOut, FarmerChatSource
from app.services import catalogue_service, chat_buying_intent, kb_service, subsidy_service

_SUBSIDY = re.compile(
    r"subsid|yojana|pm[ -]?kisan|pmfby|mahadbt|अनुदान|सब्सिडी|योजना|"
    r"மானியம்|సబ్సిడీ|ಸಬ್ಸಿಡಿ|സബ്സിഡി|ભંડોળ|ਸਬਸਿਡੀ|ভর্তুকি|ସବସିଡି|سبسڈی",
    re.IGNORECASE,
)
_NO_KNOWLEDGE = {
    "en": "I don’t have enough information to answer that. Can you share a little more detail?",
    "hi": "इसका जवाब देने के लिए मेरे पास पर्याप्त जानकारी नहीं है। क्या आप थोड़ा और बता सकते हैं?",
    "mr": "उत्तर देण्यासाठी माझ्याकडे पुरेशी माहिती नाही. तुम्ही थोडी अधिक माहिती सांगू शकता का?",
}
_SCHEME_GUIDANCE = {
    "en": "Check these schemes with your agriculture office for current application requirements.",
    "hi": "आवेदन की मौजूदा शर्तों के लिए इन योजनाओं की जानकारी कृषि कार्यालय से लें।",
    "mr": "अर्जाच्या सध्याच्या अटींसाठी या योजनांची माहिती कृषी कार्यालयातून घ्या.",
}
_NO_SCHEMES = {
    "en": "Ask your agriculture office which schemes are open and what you need to apply.",
    "hi": "कौन-सी योजनाएँ खुली हैं और आवेदन के लिए क्या चाहिए, यह कृषि कार्यालय से पूछें।",
    "mr": "कोणत्या योजना खुल्या आहेत आणि अर्जासाठी काय लागेल, हे कृषी कार्यालयात विचारा.",
}
_CATALOGUE = {
    "en": "The shared tractor catalogue lists these matches.",
    "hi": "साझा ट्रैक्टर सूची में ये मॉडल मिले।",
    "mr": "सामायिक ट्रॅक्टर सूचीमध्ये ही मॉडेल्स सापडली.",
}
_COMMERCIAL_TERMS = re.compile(
    r"\b(?:prices?|discounts?|deliver(?:y|ed|ies|ing|s)?|ex-showroom|on-road)\b|"
    r"किंमत|कीमत|सूट|छूट|डिलिव्हरी|डिलीवरी",
    re.IGNORECASE,
)
_ELIGIBILITY_PROMISE = re.compile(
    r"\b(?:eligib\w*|qualif\w*)\b|पात्र|योग्य|गारंटी|हमी",
    re.IGNORECASE,
)
_DEALER_REFERRAL = {
    "en": "Ask a verified dealer for current prices, offers or delivery information.",
    "hi": "मौजूदा कीमत, ऑफ़र या डिलीवरी की जानकारी सत्यापित डीलर से लें।",
    "mr": "सध्याची किंमत, ऑफर किंवा डिलिव्हरीची माहिती पडताळलेल्या डीलरकडून घ्या.",
}


def _message(locale: str, strings: dict[str, str]) -> str:
    return strings.get(locale, strings["en"])


async def _scheme_reply(
    session: AsyncSession, farmer: Farmer, request: FarmerChatIn
) -> FarmerChatOut:
    language = request.language
    guidance = await subsidy_service.check_eligibility(session, farmer)
    if not guidance.matches:
        return FarmerChatOut(reply=_message(language, _NO_SCHEMES))
    sources = []
    labels = []
    named = [
        scheme
        for scheme in guidance.matches
        if scheme.name.casefold().split(" (", 1)[0] in request.message.casefold()
        or (scheme.name_local and scheme.name_local in request.message)
    ]
    central = [scheme for scheme in guidance.matches if scheme.scope == "central"]
    local = [scheme for scheme in guidance.matches if scheme.scope != "central"]
    for scheme in named or [*central[:2], *local[:2]]:
        title = scheme.name_local if language in {"hi", "mr"} and scheme.name_local else scheme.name
        labels.append(f"• {title}")
        if scheme.source_url:
            try:
                sources.append(FarmerChatSource(title=title, url=HttpUrl(scheme.source_url)))
            except ValidationError:
                continue
    return FarmerChatOut(
        reply="\n".join([_message(language, _SCHEME_GUIDANCE), *labels]), sources=sources
    )


async def answer(session: AsyncSession, farmer: Farmer, request: FarmerChatIn) -> FarmerChatOut:
    language = request.language
    fallback = FarmerChatOut(reply=_message(language, _NO_KNOWLEDGE))
    if injection_reason(request.message):
        return fallback
    if _SUBSIDY.search(request.message):
        return await _scheme_reply(session, farmer, request)
    buying_interest = await chat_buying_intent.draft_offer(session, farmer.id, request)
    if _COMMERCIAL_TERMS.search(request.message):
        return FarmerChatOut(
            reply=_message(language, _DEALER_REFERRAL), buying_interest=buying_interest
        )

    lookup = request.message
    matches = await catalogue_service.find_shared_models(session, lookup)
    if matches:
        models = [
            f"• {brand} {model}" + (f" · {hp} HP" if hp is not None else "")
            for brand, model, hp in matches
        ]
        return FarmerChatOut(
            reply="\n".join([_message(language, _CATALOGUE), *models]),
            buying_interest=buying_interest,
        )
    if buying_interest:
        return FarmerChatOut(
            reply="\n".join([_message(language, _CATALOGUE), buying_interest.model]),
            buying_interest=buying_interest,
        )

    prior_question = next(
        (turn.text for turn in reversed(request.history) if turn.role == "user"), ""
    )
    snippets = await kb_service.search(
        session, query=f"{lookup} {prior_question[:250]}", k=3, shared_only=True
    )
    if not snippets:
        return fallback
    payload = {
        "question": request.message,
        "history": [turn.model_dump() for turn in request.history],
        "shared_knowledge": [hit["text"][:750] for hit in snippets],
    }
    try:
        result = await get_llm_provider().complete_json(
            model=settings.agent_model_cheap,
            system=system_prompt(language),
            messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            schema=REPLY_SCHEMA,
        )
    except LLMError:
        return fallback
    reply = result.data.get("reply")
    if (
        not isinstance(reply, str)
        or not 0 < len(reply.strip()) <= 1200
        or output_violation(reply)
        or _COMMERCIAL_TERMS.search(reply)
        or _ELIGIBILITY_PROMISE.search(reply)
    ):
        return fallback
    return FarmerChatOut(reply=reply.strip())
