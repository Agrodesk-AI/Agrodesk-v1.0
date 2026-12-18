"""Transactional usage accounting for dealer actions."""

from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Dealer, KbChunk, OutboxItem, Plan, Subscription, UsageLedger
from app.models.usage_ledger import USAGE_TYPES, UsageType
from app.schemas.usage import LedgerMetricOut


def current_month() -> date:
    return datetime.now(UTC).date().replace(day=1)


async def _initial_quantity(
    session: AsyncSession, dealer_id: UUID, metric: UsageType, month: date
) -> int:
    if metric == "kb_storage":
        return int(
            await session.scalar(
                select(func.coalesce(func.sum(func.octet_length(KbChunk.text)), 0)).where(
                    KbChunk.dealer_id == dealer_id
                )
            )
            or 0
        )
    if metric == "wa_messages":
        return int(
            await session.scalar(
                select(func.count(OutboxItem.id)).where(
                    OutboxItem.dealer_id == dealer_id,
                    OutboxItem.status == "sent",
                    OutboxItem.kind.in_(("wa_session", "wa_image", "wa_template")),
                    OutboxItem.updated_at >= datetime.combine(month, time.min, tzinfo=UTC),
                )
            )
            or 0
        )
    return int(
        await session.scalar(
            select(Dealer.tokens_used_this_month).where(
                Dealer.id == dealer_id, Dealer.token_usage_month == month
            )
        )
        or 0
    )


def _metric_rows(dealer_id: UUID, metric: UsageType):
    return select(UsageLedger).where(UsageLedger.dealer_id == dealer_id, UsageLedger.type == metric)


async def _hard_limit(session: AsyncSession, row: UsageLedger) -> int | None:
    if row.type == "agent_tokens":
        dealer_cap = await session.scalar(
            select(Dealer.token_budget_monthly).where(Dealer.id == row.dealer_id)
        )
        return min((cap for cap in (row.limit_hard, dealer_cap) if cap is not None), default=None)
    if row.type == "wa_messages" and row.limit_hard is None:
        plan = await session.scalar(
            select(Plan.limits)
            .join(Subscription, Subscription.plan_id == Plan.id)
            .where(Subscription.dealer_id == row.dealer_id, Subscription.status == "active")
        )
        return (plan or {}).get("wa_messages_per_month") or None
    return row.limit_hard


async def check_usage(
    session: AsyncSession,
    dealer_id: UUID,
    metric: UsageType,
    *,
    amount: int = 1,
    month: date | None = None,
) -> tuple[UsageLedger, bool]:
    """Lock a dealer's metric until its action commits. The caller records actual usage."""
    month = month or current_month()
    rows = _metric_rows(dealer_id, metric)
    current = rows.where(UsageLedger.month == month).with_for_update()
    row = await session.scalar(current)
    if row is None:
        prior = await session.scalar(
            rows.where(UsageLedger.month < month).order_by(UsageLedger.month.desc()).limit(1)
        )
        await session.execute(
            insert(UsageLedger)
            .values(
                dealer_id=dealer_id,
                type=metric,
                month=month,
                quantity=await _initial_quantity(session, dealer_id, metric, month),
                limit_soft=prior.limit_soft if prior else None,
                limit_hard=prior.limit_hard if prior else None,
            )
            .on_conflict_do_nothing()
        )
        row = (await session.scalars(current)).one()
    hard = await _hard_limit(session, row)
    return row, hard is None or row.quantity + amount <= hard


def record_usage(row: UsageLedger, amount: int) -> None:
    row.quantity += amount


async def get_usage_summary(session: AsyncSession, dealer_id: UUID) -> dict[str, LedgerMetricOut]:
    month = current_month()
    summary: dict[str, LedgerMetricOut] = {}
    for metric in USAGE_TYPES:
        row = await session.scalar(
            _metric_rows(dealer_id, metric)
            .where(UsageLedger.month <= month)
            .order_by(UsageLedger.month.desc())
            .limit(1)
        )
        if row is None or row.month != month:
            row = UsageLedger(
                dealer_id=dealer_id,
                type=metric,
                month=month,
                quantity=await _initial_quantity(session, dealer_id, metric, month),
                limit_soft=row.limit_soft if row else None,
                limit_hard=row.limit_hard if row else None,
            )
        hard = await _hard_limit(session, row)
        summary[metric] = LedgerMetricOut(
            quantity=row.quantity,
            limit_soft=row.limit_soft,
            limit_hard=hard,
            soft_limit_reached=row.limit_soft is not None and row.quantity >= row.limit_soft,
            hard_limit_reached=hard is not None and row.quantity >= hard,
        )
    return summary
