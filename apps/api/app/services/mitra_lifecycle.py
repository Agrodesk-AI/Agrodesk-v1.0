"""Mitra M3: move a lead's stage and score from what Mitra did and learned.

Rules (arya/upgrades/2026-12-10-e8-mitra-agent.md, M3):
  * Mitra sends a lead its first message           -> new -> contacted
  * Mitra knows the model AND the purchase timeline -> contacted -> qualified
  * Score only goes up, never touches 'dead' (staff decide that):
      timeline now / within_1_month              -> hot
      timeline 1_3_months / later, or a model     -> warm
Every change is a timeline event with actor_type='agent'. These moves do NOT
stop a routed lead's re-route SLA clock: only a person responding does that.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Lead, LeadEvent

HOT_TIMELINES = {"now", "within_1_month"}
WARM_TIMELINES = {"1_3_months", "later"}
_RANK = {None: 0, "warm": 1, "hot": 2}


def _event(session: AsyncSession, lead: Lead, type_: str, payload: dict) -> None:
    session.add(
        LeadEvent(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            type=type_,
            payload={**payload, "agent": "mitra"},
            actor_type="agent",
            occurred_at=datetime.now(UTC),
        )
    )


def _move(session: AsyncSession, lead: Lead, to: str, why: str) -> None:
    _event(session, lead, "stage_changed", {"from": lead.stage, "to": to, "notes": why})
    lead.stage = to


def mark_contacted(session: AsyncSession, lead: Lead, *, why: str = "mitra_message") -> bool:
    if lead.stage != "new":
        return False
    _move(session, lead, "contacted", why)
    return True


def score_for(facts: dict) -> str | None:
    timeline = facts.get("purchase_timeline")
    if timeline in HOT_TIMELINES:
        return "hot"
    if timeline in WARM_TIMELINES or facts.get("model_interest"):
        return "warm"
    return None


def apply_facts(session: AsyncSession, lead: Lead, facts: dict) -> dict:
    """Returns what changed: {"stage": ..., "score": ...} (keys only when changed)."""
    changed: dict = {}
    known_timeline = facts.get("purchase_timeline") not in (None, "", "unknown")
    if lead.stage == "contacted" and facts.get("model_interest") and known_timeline:
        _move(session, lead, "qualified", "model_and_timeline_known")
        changed["stage"] = "qualified"

    new = score_for(facts)
    if lead.score != "dead" and new and _RANK[new] > _RANK.get(lead.score, 0):
        _event(
            session,
            lead,
            "note",
            {
                "kind": "agent_scored",
                "from": lead.score,
                "to": new,
                "purchase_timeline": facts.get("purchase_timeline"),
                "model_interest": facts.get("model_interest"),
            },
        )
        lead.score = new
        changed["score"] = new
    return changed
