"""Short acknowledgements so a handoff never leaves the customer in silence.

Two cases, one rule: say one honest line in the customer's language, then let staff take over.
- Text Mitra cannot answer (price, delivery, complaint, low confidence, LLM failure) gets
  "our team will reply here".
- A voice note or photo gets a kind-specific "I can't read that yet — please type it".
- A prompt-injection attempt gets nothing.

Machine-authored hi/mr copy — same native-speaker pass as the other customer-facing strings.
"""

from __future__ import annotations

MEDIA_KINDS = ("audio", "image", "video", "document", "sticker", "unknown")

_MEDIA: dict[str, dict[str, str]] = {
    "en": {
        "audio": "I got your voice message. I can't listen to it yet — please type your "
        "question and I'll help right away.",
        "image": "I got your photo. I can't look at photos yet — please type your question "
        "and I'll help right away.",
        "video": "I got your video. I can't watch videos yet — please type your question and "
        "I'll help right away.",
        "document": "I got your document. I can't open files yet — please type your question "
        "and I'll help right away.",
        "sticker": "Thanks for the sticker! Please type your question and I'll help right away.",
        "unknown": "I got your attachment. I can't open it yet — please type your question and "
        "I'll help right away.",
    },
    "hi": {
        "audio": "आपका वॉइस मैसेज मिला। मैं उसे अभी सुन नहीं सकता — कृपया अपना सवाल टाइप करके "
        "भेजें, मैं तुरंत मदद करूँगा।",
        "image": "आपकी फ़ोटो मिली। मैं उसे अभी देख नहीं सकता — कृपया अपना सवाल टाइप करके भेजें, "
        "मैं तुरंत मदद करूँगा।",
        "video": "आपका वीडियो मिला। मैं उसे अभी देख नहीं सकता — कृपया अपना सवाल टाइप करके भेजें।",
        "document": "आपका दस्तावेज़ मिला। मैं उसे अभी खोल नहीं सकता — कृपया अपना सवाल टाइप करके भेजें।",
        "sticker": "स्टिकर के लिए धन्यवाद! कृपया अपना सवाल टाइप करके भेजें।",
        "unknown": "आपका अटैचमेंट मिला। मैं उसे अभी खोल नहीं सकता — कृपया अपना सवाल टाइप करके भेजें।",
    },
    "mr": {
        "audio": "तुमचा व्हॉइस मेसेज मिळाला. मी तो अजून ऐकू शकत नाही — कृपया तुमचा प्रश्न टाइप "
        "करून पाठवा, मी लगेच मदत करेन.",
        "image": "तुमचा फोटो मिळाला. मी तो अजून पाहू शकत नाही — कृपया तुमचा प्रश्न टाइप करून पाठवा.",
        "video": "तुमचा व्हिडिओ मिळाला. मी तो अजून पाहू शकत नाही — कृपया तुमचा प्रश्न टाइप करून पाठवा.",
        "document": "तुमचा दस्तऐवज मिळाला. मी तो अजून उघडू शकत नाही — कृपया तुमचा प्रश्न टाइप करून पाठवा.",
        "sticker": "स्टिकरसाठी धन्यवाद! कृपया तुमचा प्रश्न टाइप करून पाठवा.",
        "unknown": "तुमचे अटॅचमेंट मिळाले. मी ते अजून उघडू शकत नाही — कृपया तुमचा प्रश्न टाइप करून पाठवा.",
    },
}

_HANDOFF: dict[str, str] = {
    "en": "Thanks for your message. Our team will reply here.",
    "hi": "आपके संदेश के लिए धन्यवाद। हमारी टीम यहीं जवाब देगी।",
    "mr": "तुमच्या संदेशाबद्दल धन्यवाद. आमची टीम इथेच उत्तर देईल.",
}

# Reasons that must not get a reply: engaging with an injection attempt only encourages it.
_SILENT_REASONS = frozenset({"prompt_injection"})


def _language(language: str | None) -> str:
    code = (language or "").lower()[:2]
    return code if code in _HANDOFF else "en"


def media_ack(kind: str | None, language: str | None) -> str:
    """Reply asking for text; unknown kinds and languages fall back to English / generic."""
    copy = _MEDIA[_language(language)]
    return copy.get(kind or "unknown", copy["unknown"])


def handoff_ack(reason: str | None, language: str | None) -> str | None:
    """One line for a handoff, or None when Mitra should stay silent for this reason."""
    if reason in _SILENT_REASONS:
        return None
    if reason and reason.startswith("media:"):
        return media_ack(reason.split(":", 1)[1], language)
    return _HANDOFF[_language(language)]


def is_media_reason(reason: str | None) -> bool:
    return bool(reason and reason.startswith("media:"))


__all__ = ["MEDIA_KINDS", "handoff_ack", "is_media_reason", "media_ack"]
