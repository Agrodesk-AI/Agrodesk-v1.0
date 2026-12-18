"""Mitra's routing rules, shared by the graph and the offline eval harness.

`build_graph` and `app.agent.evals` both call these functions, so a prompt change is scored
against the same decisions production makes. Keep this module free of I/O: no session, no LLM.
"""

from __future__ import annotations

from app.agent import guards

# Intents a human must answer: Mitra never negotiates price, delivery or complaints.
ESCALATE_INTENTS = frozenset({"price_or_discount", "delivery", "complaint"})


def input_handoff_reason(text: str) -> str | None:
    """Message-level guard that runs before the LLM. `None` means the draft may proceed."""
    return guards.injection_reason(text) or guards.escalation_reason(text)


def output_reason(draft: dict, *, min_confidence: float) -> str | None:
    """Post-draft gate. `None` means the reply is safe to send."""
    if draft["intent"] in ESCALATE_INTENTS:
        return f"intent:{draft['intent']}"
    if draft["confidence"] < min_confidence:
        return "low_confidence"
    return guards.output_violation(draft["reply"])


__all__ = ["ESCALATE_INTENTS", "input_handoff_reason", "output_reason"]
