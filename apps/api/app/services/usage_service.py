"""Usage tracking — Redis counters with write-through to Postgres."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pubsub import _get_pool
from app.models.plan import Plan
from app.models.subscription import Subscription

logger = logging.getLogger(__name__)

# Maps endpoint patterns to (counter_key, plan_limit_key)
LIMIT_MAP: dict[str, tuple[str, str]] = {
    "POST /v1/leads": ("leads", "leads_per_month"),
    "POST /v1/leads/import": ("leads", "leads_per_month"),
    "POST /v1/inbox/*/reply": ("wa_messages", "wa_messages_per_month"),
    "POST /v1/inbox/*/reply-*": ("wa_messages", "wa_messages_per_month"),
    "POST /v1/stock": ("stock_listings", "stock_listings"),
    "POST /v1/stock/import": ("stock_listings", "stock_listings"),
    "POST /v1/service/jobs": ("service_jobs", "service_jobs_per_month"),
    "POST /v1/users": ("staff_members", "staff_members"),
    "POST /v1/kb/documents": ("kb_documents", "kb_documents"),
}

# Feature flags checked at feature entry
FEATURE_GATES: dict[str, str] = {
    "mitra_agent": "mitra_agent",
    "recovery_agent": "recovery_agent",
    "service_agent": "service_agent",
    "voice_calls": "voice_calls",
    "owner_brief": "owner_brief",
    "pdf_export": "pdf_export",
    "csv_import": "csv_import",
    "farmer_routing": "farmer_routing",
    "community": "community",
    "api_access": "api_access",
}

PLAN_CACHE_TTL = 300  # 5 min
COUNTER_TTL = 40 * 86400  # ~40 days (covers any month + buffer)


def _month_key() -> str:
    """Current year-month string for counter keys."""
    return datetime.now(UTC).strftime("%Y-%m")


def _counter_redis_key(dealer_id: UUID, counter: str) -> str:
    """Redis key: usage:{dealer_id}:{YYYY-MM}:{counter}"""
    return f"usage:{dealer_id}:{_month_key()}:{counter}"


def _plan_cache_key(dealer_id: UUID) -> str:
    return f"plan_limits:{dealer_id}"


async def _redis() -> aioredis.Redis:
    return aioredis.Redis(connection_pool=_get_pool())


async def get_plan_limits(
    session: AsyncSession, dealer_id: UUID
) -> dict:
    """Get dealer's plan limits (cached in Redis, 5 min TTL)."""
    r = await _redis()
    cache_key = _plan_cache_key(dealer_id)

    # Try cache first
    cached = await r.hgetall(cache_key)
    if cached:
        return {k: int(v) for k, v in cached.items()}

    # Load from DB
    row = (
        await session.execute(
            select(Plan.limits, Plan.features)
            .join(Subscription, Subscription.plan_id == Plan.id)
            .where(Subscription.dealer_id == dealer_id, Subscription.status == "active")
        )
    ).first()

    if not row:
        return {}

    limits = row[0] or {}
    features = row[1] or {}
    limit_map = {k: str(v) for k, v in limits.items()}
    feat_map = {f"feat_{k}": "1" if v else "0" for k, v in features.items()}
    combined = {**limit_map, **feat_map}

    if combined:
        await r.hset(cache_key, mapping=combined)
        await r.expire(cache_key, PLAN_CACHE_TTL)

    return {k: int(v) for k, v in combined.items()}


async def get_counter(dealer_id: UUID, counter_key: str) -> int:
    """Read current month's counter value from Redis."""
    r = await _redis()
    val = await r.get(_counter_redis_key(dealer_id, counter_key))
    return int(val) if val else 0


async def increment_counter(dealer_id: UUID, counter_key: str, amount: int = 1) -> int:
    """Increment counter, return new value. Sets TTL on first use."""
    r = await _redis()
    key = _counter_redis_key(dealer_id, counter_key)
    new_val = await r.incrby(key, amount)
    if new_val == amount:
        await r.expire(key, COUNTER_TTL)
    return new_val


async def check_limit(
    session: AsyncSession, dealer_id: UUID, counter_key: str, limit_key: str
) -> tuple[bool, int, int]:
    """Check if operation allowed. Returns (allowed, current, limit)."""
    limits = await get_plan_limits(session, dealer_id)
    limit = limits.get(limit_key, 0)
    if limit == 0:
        # No limit set = unlimited
        return (True, 0, 0)

    current = await get_counter(dealer_id, counter_key)
    return (current < limit, current, limit)


async def check_feature(
    session: AsyncSession, dealer_id: UUID, feature: str
) -> bool:
    """Check if feature is enabled for dealer's plan."""
    limits = await get_plan_limits(session, dealer_id)
    return limits.get(f"feat_{feature}", 0) == 1


async def get_usage_summary(
    session: AsyncSession, dealer_id: UUID
) -> dict:
    """Full usage summary for dealer dashboard."""
    limits = await get_plan_limits(session, dealer_id)
    r = await _redis()
    month = _month_key()
    prefix = f"usage:{dealer_id}:{month}:"

    counters = {}
    for _ep, (counter_key, limit_key) in LIMIT_MAP.items():
        if counter_key in counters:
            continue
        val = await r.get(f"{prefix}{counter_key}")
        limit = limits.get(limit_key, 0)
        counters[counter_key] = {
            "current": int(val) if val else 0,
            "limit": limit,
            "pct": round((int(val or 0) / limit) * 100, 1) if limit else 0,
        }

    features = {
        k: limits.get(f"feat_{k}", 0) == 1
        for k in FEATURE_GATES
    }

    return {"period": month, "counters": counters, "features": features}


async def flush_to_postgres(session: AsyncSession, dealer_id: UUID) -> None:
    """Nightly job: write Redis counters to usage_counters table."""
    r = await _redis()
    month = _month_key()
    prefix = f"usage:{dealer_id}:{month}:"

    counters = {}
    for _ep, (counter_key, _lk) in LIMIT_MAP.items():
        if counter_key in counters:
            continue
        val = await r.get(f"{prefix}{counter_key}")
        if val:
            counters[counter_key] = int(val)

    if counters:
        await session.execute(
            text(
                """INSERT INTO usage_counters (dealer_id, period, counters)
                VALUES (:did, :period, :counters::jsonb)
                ON CONFLICT (dealer_id, period)
                DO UPDATE SET counters = :counters::jsonb, updated_at = now()"""
            ),
            {"did": str(dealer_id), "period": month, "counters": str(counters).replace("'", '"')},
        )
