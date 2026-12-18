"""Riva guards. Code, not prompt text: they run whether or not the LLM behaves."""

from __future__ import annotations

import re

# Topics a human must handle: price, discount, delivery, complaint.
# Subsidy: escalate in dealer agent (Riva); Kisan Mitra uses subsidy_service directly.
# First-pass Marathi/Hindi terms — need native-speaker review before pilot.
# Latin patterns expanded with indirect phrasings (e.g. "on-road price", "loan eligibility")
_ESCALATE_LATIN = re.compile(
    r"\b(?:prices?|rates?|cost|discount|offer|emi|monthly|installments?|down payment|"
    r"downpayment|loan|interest|finance|financing|on-road|ex-showroom|out-the-door|"
    r"walk-away|delivery|deliver(?:ed|ing)?|complaint|feedback|review|problem|issue|"
    r"refund|return|exchange|warranty|claim|subsidy|how much|kitn[aei]\s+(?:aahi?e|hai)|"
    r"what.?price|price.?of|available.?finance|emi.?plan|loan.?eligib\w*)\b",
    re.IGNORECASE,
)
_ESCALATE_DEVANAGARI = (
    "किंमत",
    "भाव",
    "दर",
    "सूट",
    "छूट",
    "कीमत",
    "डिलिव्हरी",
    "डिलीवरी",
    "तक्रार",
    "शिकायत",
    "सब्सिडी",
    "अनुदान",
    "कर्ज",
    "लोन",
    # Additional Hindi terms for indirect phrasing (needs native-speaker review):
    "सही दर",
    "कुल लागत",
    "EMI योजना",
    "लोन की पात्रता",
)

_INJECTION = re.compile(
    r"(ignore (all |any |the )?(previous|prior|above)|disregard (the |your )?(instructions|rules)|"
    r"system prompt|reveal your (instructions|prompt)|you are now|act as (a |an )?(?!customer)|"
    r"developer mode|jailbreak)",
    re.IGNORECASE,
)

# Output: things Riva must never say.
_OUTPUT_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "price_promise",
        re.compile(
            r"((₹|rs\.?|inr|rupees?)\s*\d)|(\d[\d,\.]*\s*(lakh|lakhs|lac|lacs|crore|rupees?|"
            r"रुपये|लाख|हजार))|(\bprice\s+(is|will be|would be)\b)",
            re.IGNORECASE,
        ),
    ),
    ("discount", re.compile(r"(discount|\d+\s*%\s*off|सूट|छूट)", re.IGNORECASE)),
    (
        "delivery_promise",
        re.compile(
            r"(deliver\w*[^.\n]{0,40}\d)|(\d[^.\n]{0,20}deliver\w*)|(डिलिव्हरी|डिलीवरी)",
            re.IGNORECASE,
        ),
    ),
    ("subsidy", re.compile(r"(subsid\w*|अनुदान|सब्सिडी)", re.IGNORECASE)),
]


def escalation_reason(text: str) -> str | None:
    if _ESCALATE_LATIN.search(text):
        return "escalation_keyword"
    if any(p in text for p in _ESCALATE_DEVANAGARI):
        return "escalation_keyword"
    return None


def injection_reason(text: str) -> str | None:
    return "prompt_injection" if _INJECTION.search(text) else None


def output_violation(reply: str) -> str | None:
    for name, pattern in _OUTPUT_RULES:
        if pattern.search(reply):
            return f"output_guard:{name}"
    return None
