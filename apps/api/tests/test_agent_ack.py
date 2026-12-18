"""Acknowledgements sent on a handoff: the customer is never left in silence.

No DB here; the graph path that actually enqueues them is covered in test_agent.py and
test_inbox.py. This pins the copy and the silent-reason rule, because a bad lookup would crash
the handoff instead of replying.
"""

import pytest

from app.agent.ack import MEDIA_KINDS, handoff_ack, is_media_reason, media_ack

HANDOFF_REASONS = [
    "escalation_keyword",
    "intent:price_or_discount",
    "intent:delivery",
    "intent:complaint",
    "low_confidence",
    "output_guard:price_promise",
    "llm_invalid_output",
    "llm_error:timeout",
]


# ---------- media ----------


def test_audio_ack_is_honest_and_asks_for_text():
    reply = media_ack("audio", "en")
    assert "voice" in reply.lower()
    assert "type" in reply.lower()  # asks for text instead of guessing


def test_language_and_kind_choose_the_copy():
    assert media_ack("image", "hi") != media_ack("image", "en")
    assert media_ack("video", "mr") != media_ack("video", "en")
    assert media_ack("image", "hi").startswith("आपकी फ़ोटो")
    assert "फोटो" in media_ack("image", "mr")


@pytest.mark.parametrize("language", [None, "", "ta", "en-IN"])
def test_unknown_language_falls_back_to_english(language):
    assert media_ack("audio", language) == media_ack("audio", "en")
    assert handoff_ack("escalation_keyword", language) == handoff_ack("escalation_keyword", "en")


@pytest.mark.parametrize("kind", [None, "", "location"])
def test_unknown_media_kind_falls_back_to_generic(kind):
    assert media_ack(kind, "en") == media_ack("unknown", "en")


@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_every_language_covers_every_media_kind(language):
    for kind in MEDIA_KINDS:
        assert media_ack(kind, language).strip()


# ---------- text handoffs ----------


@pytest.mark.parametrize("reason", HANDOFF_REASONS)
@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_text_handoffs_get_one_line_in_the_customers_language(reason, language):
    reply = handoff_ack(reason, language)
    assert reply is not None and reply.strip()
    assert reply == handoff_ack("escalation_keyword", language)  # one generic, honest line


def test_handoff_copy_differs_by_language():
    assert len({handoff_ack("escalation_keyword", lang) for lang in ("en", "hi", "mr")}) == 3


def test_handoff_copy_does_not_promise_prices_or_timing():
    reply = (handoff_ack("intent:price_or_discount", "en") or "").lower()
    for word in ("₹", "rs", "price", "discount", "minutes", "hours", "today", "tomorrow"):
        assert word not in reply


def test_prompt_injection_gets_no_reply():
    assert handoff_ack("prompt_injection", "en") is None
    assert handoff_ack("prompt_injection", "mr") is None


def test_media_reason_uses_the_media_copy():
    assert handoff_ack("media:audio", "hi") == media_ack("audio", "hi")
    assert handoff_ack("media:unknown", "en") == media_ack("unknown", "en")


@pytest.mark.parametrize(
    "reason,media",
    [
        ("media:audio", True),
        ("media:unknown", True),
        ("escalation_keyword", False),
        ("llm_error:timeout", False),
        (None, False),
    ],
)
def test_is_media_reason(reason, media):
    assert is_media_reason(reason) is media
