"""Owner-only agent statistics.

Stats per dealer (from the JWT principal) aggregated over all agent_runs.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.models import AgentRun

router = APIRouter(prefix="/v1/agent", tags=["agent"])  # no owner prefix; handled by require_role


def _format(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


@router.get("/stats", response_model=dict[str, Any])
async def agent_stats(
    principal: dict = Depends(require_role("owner")),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict[str, Any]:
    """Owner-only agent run statistics.

    Returns daily run counts, outcome/reason mix, token/cost aggregates,
    latency percentiles, and per-model breakdown for the authenticated dealer.
    """
    dealer_id = UUID(str(principal["dealer_id"]))

    # -------- daily run counts (last 30 days) --------
    thirty_days_ago = datetime.now(UTC) - timedelta(days=30)

    daily = (
        await session.execute(
            select(
                func.date_trunc("day", AgentRun.created_at).label("day"),
                func.count().label("runs"),
            )
            .where(
                AgentRun.dealer_id == dealer_id,
                AgentRun.created_at >= thirty_days_ago,
            )
            .group_by("day")
            .order_by("day")
        )
    ).all()
    daily_counts: dict[str, int] = {}
    for day, runs in daily:
        daily_counts[_format(day)] = runs

    # -------- outcome mix --------
    outcomes = (
        await session.execute(
            select(AgentRun.outcome, func.count())
            .where(AgentRun.dealer_id == dealer_id)
            .group_by(AgentRun.outcome)
        )
    ).all()
    outcome_mix: dict[str, int] = {o: c for o, c in outcomes}

    # -------- reason mix (handoff + guard reasons) --------
    reasons = (
        await session.execute(
            select(AgentRun.reason, func.count())
            .where(AgentRun.dealer_id == dealer_id, AgentRun.reason.isnot(None))
            .group_by(AgentRun.reason)
        )
    ).all()
    reason_mix: dict[str, int] = {r: c for r, c in reasons}

    # -------- guard hit breakdown (from the reason prefix) --------
    guard_counts: dict[str, int] = {}
    all_reasons = await session.scalars(
        select(AgentRun.reason).where(AgentRun.dealer_id == dealer_id, AgentRun.reason.isnot(None))
    )
    for r in all_reasons:
        if r.startswith("intent:"):
            guard_counts.setdefault("intent_escalation", 0)
            guard_counts["intent_escalation"] += 1
        elif r == "low_confidence":
            guard_counts.setdefault("low_confidence", 0)
            guard_counts["low_confidence"] += 1
        elif r == "output_guard:price_promise" or r.startswith("output_guard:"):
            guard_counts.setdefault("output_guard", 0)
            guard_counts["output_guard"] += 1
        elif any(
            r == k
            for k in (
                "media:audio",
                "media:image",
                "media:video",
                "media:document",
                "media:sticker",
            )
        ):
            guard_counts.setdefault("media_handoff", 0)
            guard_counts["media_handoff"] += 1
        elif r == "prompt_injection":
            guard_counts.setdefault("prompt_injection", 0)
            guard_counts["prompt_injection"] += 1
        elif r == "opted_out":
            guard_counts.setdefault("opt_out", 0)
            guard_counts["opt_out"] += 1
        elif r == "human_owned":
            guard_counts.setdefault("human_owned", 0)
            guard_counts["human_owned"] += 1
        else:
            guard_counts.setdefault("other", 0)
            guard_counts["other"] += 1

    # -------- tokens & cost aggregates --------
    tokens_in_sum = await session.scalar(
        select(func.sum(AgentRun.tokens_in)).where(AgentRun.dealer_id == dealer_id)
    )
    tokens_out_sum = await session.scalar(
        select(func.sum(AgentRun.tokens_out)).where(AgentRun.dealer_id == dealer_id)
    )
    cost_sum = await session.scalar(
        select(func.sum(AgentRun.cost_usd)).where(AgentRun.dealer_id == dealer_id)
    )

    # -------- latency percentiles (p50, p95) --------
    p50 = await session.scalar(
        select(func.percentile_cont(0.5).within_group(AgentRun.latency_ms)).where(
            AgentRun.dealer_id == dealer_id
        )
    )
    p95 = await session.scalar(
        select(func.percentile_cont(0.95).within_group(AgentRun.latency_ms)).where(
            AgentRun.dealer_id == dealer_id
        )
    )

    # -------- per-model breakdown --------
    model_rows = (
        await session.execute(
            select(AgentRun.model, func.count())
            .where(AgentRun.dealer_id == dealer_id, AgentRun.model.isnot(None))
            .group_by(AgentRun.model)
        )
    ).all()
    model_breakdown: dict[str, int] = {m: c for m, c in model_rows}

    # -------- runs with summary updated --------
    summative = await session.scalar(
        select(func.count(AgentRun.id)).where(
            AgentRun.dealer_id == dealer_id, AgentRun.summary_updated.is_(True)
        )
    )

    # -------- build response --------
    total_runs = sum(outcome_mix.values()) or 0

    return {
        "total_runs": total_runs,
        "daily_counts": daily_counts,
        "outcome_mix": outcome_mix,
        "reason_mix": reason_mix,
        "guard_hits": guard_counts,
        "tokens_in": tokens_in_sum or 0,
        "tokens_out": tokens_out_sum or 0,
        "cost_usd": float(cost_sum or 0),
        "latency_ms": {"p50": p50 or 0, "p95": p95 or 0},
        "model_breakdown": model_breakdown,
        "runs_with_summary": summative or 0,
    }
