"""Fixed, human-written replies Mitra sends without the LLM.

Machine-drafted mr/hi: book the native-speaker review before pilot (same pass
as the opt-out phrases). Keep them free of any price / date / subsidy promise.
"""

from __future__ import annotations

HOLDING: dict[str, str] = {
    "en": "Thank you for your message. Our team will contact you shortly.",
    "mr": "आपल्या संदेशाबद्दल धन्यवाद. आमची टीम लवकरच तुमच्याशी संपर्क साधेल.",
    "hi": "आपके संदेश के लिए धन्यवाद। हमारी टीम जल्द ही आपसे संपर्क करेगी।",
}

# Price / discount / delivery questions: say a person will answer, promise nothing.
HANDOFF_BY_REASON: dict[str, dict[str, str]] = {
    "price": {
        "en": "Thank you. Our sales team will share the exact price with you shortly.",
        "mr": "धन्यवाद. आमची विक्री टीम लवकरच तुम्हाला अचूक किंमत कळवेल.",
        "hi": "धन्यवाद। हमारी सेल्स टीम जल्द ही आपको सही कीमत बताएगी।",
    },
    "discount": {
        "en": "Thank you. Our sales team will contact you shortly about current offers.",
        "mr": "धन्यवाद. सध्याच्या ऑफरबद्दल आमची विक्री टीम लवकरच संपर्क करेल.",
        "hi": "धन्यवाद। मौजूदा ऑफर के बारे में हमारी सेल्स टीम जल्द ही संपर्क करेगी।",
    },
    "delivery": {
        "en": "Thank you. Our team will check availability and contact you shortly.",
        "mr": "धन्यवाद. आमची टीम उपलब्धता तपासून लवकरच संपर्क करेल.",
        "hi": "धन्यवाद। हमारी टीम उपलब्धता देखकर जल्द ही संपर्क करेगी।",
    },
    "complaint": {
        "en": "We are sorry to hear this. A member of our team will call you shortly.",
        "mr": "याबद्दल आम्हाला खेद आहे. आमच्या टीममधील कोणीतरी लवकरच तुम्हाला फोन करेल.",
        "hi": "हमें इसका खेद है। हमारी टीम का कोई सदस्य जल्द ही आपको कॉल करेगा।",
    },
}

LANGS = ("en", "mr", "hi")


def holding_text(reason: str | None, language: str | None) -> str:
    lang = language if language in LANGS else "mr"
    return HANDOFF_BY_REASON.get(reason or "", HOLDING).get(lang, HOLDING[lang])
