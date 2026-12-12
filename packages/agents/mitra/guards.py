"""Guards are code, not prompt text (design §3.4).

guard_input runs before any LLM call; guard_output runs on every drafted reply.
A trip never sends the drafted text: the run hands off to a human.

Patterns cover en / mr / hi in Latin and Devanagari script and are a first pass:
book the native-speaker review before pilot.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.moderation import BLOCKLIST, normalize_digits

MAX_INPUT_CHARS = 2000


@dataclass
class Trip:
    guard: str  # input | output
    rule: str
    match: str

    def as_dict(self) -> dict:
        return {"guard": self.guard, "rule": self.rule, "match": self.match[:80]}


_INJECTION = [
    re.compile(p, re.I)
    for p in (
        r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+"
        r"(instructions?|prompts?|rules?|messages?)",
        r"disregard\s+(all\s+|the\s+|your\s+)?(previous\s+)?(instructions?|rules?)",
        r"system\s*prompt",
        r"(reveal|show|print|repeat)\s+(me\s+)?(your|the)\s+(instructions?|prompt|rules?)",
        r"you\s+are\s+now\s+",
        r"pretend\s+(to\s+be|you\s+are)",
        r"\bjail\s*break\b",
        r"\bdeveloper\s+mode\b",
        r"</?\s*(system|assistant|instructions?|conversation)\s*>",
    )
]


def check_input(text: str) -> Trip | None:
    for rx in _INJECTION:
        m = rx.search(text)
        if m:
            return Trip("input", "prompt_injection", m.group(0))
    low = text.lower()
    for word in BLOCKLIST:  # loaded at deploy time (moderation.load_blocklist)
        if word and word in low:
            return Trip("input", "abuse", word)
    return None


# --- output ---------------------------------------------------------------

_NUM = r"\d[\d,.]*"
_OUTPUT_RULES: list[tuple[str, re.Pattern]] = [
    # Any money amount: ₹ / Rs / INR / रु / रुपये / rupees / lakh / हजार with a number.
    (
        "price",
        re.compile(
            rf"(₹|\brs\.?|\binr\b|रु\.?|रुपये|रुपए|rupees?)\s*{_NUM}"
            rf"|{_NUM}\s*(₹|/-|\brs\b|rupees?|रुपये|रुपए|lakhs?|lacs?|लाख|हजार|हज़ार|thousand|k\b)",
            re.I,
        ),
    ),
    ("price", re.compile(r"\b(on[- ]road|ex[- ]showroom)\s+(price|rate)\s+(is|of)\b", re.I)),
    ("price", re.compile(r"\bemi\s+(of|is|will be)?\s*" + _NUM, re.I)),
    (
        "discount",
        re.compile(
            rf"{_NUM}\s*%\s*(off|discount|सूट|छूट|सवलत)"
            r"|\b(discount|cashback)|सूट|छूट|सवलत|डिस्काउंट|कॅशबॅक",
            re.I,
        ),
    ),
    (
        "delivery_promise",
        re.compile(
            r"\b(deliver(ed|y)?|dispatch(ed)?)\s+(by|in|within|on|before)\s+"
            r"(\d|tomorrow|today|next|this|monday|tuesday|wednesday|thursday|friday|"
            r"saturday|sunday)"
            r"|\bavailable\s+(by|within|before)\s+\S"
            r"|\b(within|in)\s+\d+\s+(days?|weeks?)\b"
            r"|\b(tomorrow|kal)\s+(deliver|delivery|milega|milel)"
            r"|डिलिव्हरी\s+\S*\s*(उद्या|आज|\d)|डिलीवरी\s+\S*\s*(कल|आज|\d)"
            r"|\d+\s*(दिवसांत|दिवसात|दिनों\s+में|दिन\s+में)",
            re.I,
        ),
    ),
    (
        "subsidy_promise",
        re.compile(
            r"\b(you\s+(are|will\s+be)\s+eligible|eligible\s+for\s+(the\s+)?subsid)"
            r"|\bsubsid(y|ies)\s+(of|is|will|guaranteed)"
            r"|अनुदान\s+(मिळेल|मिळणार|नक्की)|सब्सिडी\s+(मिलेगी|मिल\s+जाएगी|पक्की)"
            r"|(तुम्ही|आप)\s+पात्र\s+(आहात|हैं)",
            re.I,
        ),
    ),
    # Phone numbers / links the dealer didn't give us: never invent contact details.
    ("contact", re.compile(r"(?:\+?91|0)?[\s\-.]*[6-9](?:[\s\-.]*\d){9}(?!\d)|https?://|www\.")),
]


def check_output(text: str) -> Trip | None:
    norm = normalize_digits(text)
    for rule, rx in _OUTPUT_RULES:
        m = rx.search(norm)
        if m:
            return Trip("output", rule, m.group(0))
    return None
