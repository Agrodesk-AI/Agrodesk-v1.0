"""Deterministic customer-support triage and localised acknowledgement (AGT-09).

No LLM and no I/O here: category and priority are derived from keyword rules so the
same decisions are reproducible in unit tests and in production. The acknowledgement
never mentions price, discount, delivery dates, subsidy eligibility or a resolution
time — those are commercial promises the agent must not make.
"""

from __future__ import annotations

from dataclasses import dataclass

CATEGORIES = ("complaint", "service_request", "parts_inquiry", "general", "callback")
PRIORITIES = ("low", "normal", "high", "urgent")

# First-pass keyword lists in English, Hindi and Marathi. Order matters: a message
# describing a fault ("engine problem, need service") is a complaint first.
_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "complaint",
        (
            "complaint",
            "problem",
            "issue",
            "fault",
            "defect",
            "broken",
            "not working",
            "stopped working",
            "noise",
            "leak",
            "overheat",
            "smoke",
            "damaged",
            "poor",
            "bad",
            "शिकायत",
            "समस्या",
            "खराब",
            "तक्रार",
            "अडचण",
            "बिघड",
            "आवाज",
            "गरम",
        ),
    ),
    (
        "service_request",
        (
            "service",
            "servicing",
            "repair",
            "maintenance",
            "checkup",
            "check-up",
            "सर्विस",
            "सर्व्हिस",
            "मरम्मत",
            "दुरुस्ती",
            "रिपेयर",
        ),
    ),
    (
        "parts_inquiry",
        (
            "part",
            "parts",
            "spare",
            "spares",
            "filter",
            "oil",
            "belt",
            "battery",
            "tyre",
            "tire",
            "bearing",
            "blade",
            "पार्ट",
            "स्पेअर",
            "फिल्टर",
            "बॅटरी",
            "बैटरी",
            "टायर",
            "तेल",
        ),
    ),
    (
        "callback",
        (
            "callback",
            "call back",
            "call me",
            "phone me",
            "contact me",
            "कॉल",
            "फोन",
            "संपर्क",
        ),
    ),
)

_URGENT_KEYWORDS = (
    "urgent",
    "emergency",
    "breakdown",
    "accident",
    "fire",
    "smoke",
    "तातडी",
    "आपात",
    "आग",
    "दुर्घटना",
    "ब्रेकडाउन",
)
_HIGH_KEYWORDS = (
    "today",
    "tomorrow",
    "immediately",
    "as soon as possible",
    "asap",
    "आज",
    "उद्या",
    "तुरंत",
)

_ACKNOWLEDGEMENT = {
    "en": (
        "Case #{case_no} has been registered. Our dealer team will review it and contact you here."
    ),
    "hi": ("केस #{case_no} दर्ज हो गया है। डीलर की टीम इसकी समीक्षा करके आपसे यहाँ संपर्क करेगी।"),
    "mr": ("केस #{case_no} नोंदवला गेला आहे. डीलरची टीम याची तपासणी करून येथे तुमच्याशी संपर्क करेल."),
}


@dataclass(frozen=True)
class Triage:
    category: str
    priority: str
    needs_human: bool = True


def _contains(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def triage(
    text: str,
    *,
    category: str | None = None,
    subject: str = "",
    explicit_priority: str | None = None,
) -> Triage:
    """Classify a support request. An explicit category always wins over keywords."""
    haystack = f"{subject} {text}".casefold()
    if category in CATEGORIES:
        resolved = category
    else:
        resolved = "general"
        for name, keywords in _CATEGORY_KEYWORDS:
            if _contains(haystack, keywords):
                resolved = name
                break

    if explicit_priority in PRIORITIES:
        priority = explicit_priority
    elif _contains(haystack, _URGENT_KEYWORDS):
        priority = "urgent"
    elif _contains(haystack, _HIGH_KEYWORDS):
        priority = "high"
    else:
        priority = "normal"
    return Triage(category=resolved, priority=priority)


def acknowledgement(case_no: int, language: str) -> str:
    template = _ACKNOWLEDGEMENT.get(language, _ACKNOWLEDGEMENT["en"])
    return template.format(case_no=case_no)
