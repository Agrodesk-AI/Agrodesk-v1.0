"""Owner dashboard aggregates (design v1 §1.1: "a single-screen dashboard").

Every query filters by `dealer_id` explicitly, not just through RLS, because the
daily brief job builds this under the platform-admin context (belt-and-braces,
design v1 §3.1). Day / month boundaries are IST.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import and_, case, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.business_hours import IST
from app.models import Customer, Dealer, Lead, LeadEvent, LeadRoute, Task, User
from app.schemas.dashboard import (
    AttentionOut,
    ConversionFunnelOut,
    DashboardOut,
    FunnelStage,
    GuideLeadOut,
    GuideStats,
    OverdueLeadOut,
    SourceBreakdownOut,
    SourceCount,
    StaffRow,
    StageCount,
    Totals,
)
from app.services import maintenance_service

OPEN_STAGES = ("new", "contacted", "qualified", "visit_planned", "negotiation")
CLOSED_STAGES = ("won", "lost")
LIST_LIMIT = 5
GUIDE_DUE_SOON = timedelta(hours=1)
GUIDE_WINDOW = timedelta(days=30)


def ist_bounds(now: datetime) -> tuple[date, datetime, datetime, datetime]:
    """(IST date, start of IST day, start of next IST day, start of IST month), all UTC-aware."""
    local = now.astimezone(IST)
    day = local.date()
    start = datetime.combine(day, time(0), tzinfo=IST)
    month = datetime.combine(day.replace(day=1), time(0), tzinfo=IST)
    return (
        day,
        start.astimezone(UTC),
        (start + timedelta(days=1)).astimezone(UTC),
        month.astimezone(UTC),
    )


async def build(
    session: AsyncSession, dealer_id: UUID, now: datetime | None = None
) -> DashboardOut:
    now = now or datetime.now(UTC)
    day, day_start, day_end, month_start = ist_bounds(now)
    dealer = await session.get(Dealer, dealer_id)
    if dealer is None:
        raise LookupError("dealer_not_found")

    is_open = Lead.stage.in_(OPEN_STAGES)
    is_overdue = and_(is_open, Lead.next_action_at.is_not(None), Lead.next_action_at < now)
    lost_this_month = exists().where(
        LeadEvent.lead_id == Lead.id,
        LeadEvent.dealer_id == dealer_id,
        LeadEvent.type == "stage_changed",
        LeadEvent.payload["to"].astext == "lost",
        LeadEvent.occurred_at >= month_start,
    )

    # ---- totals, one pass over leads ----
    t = (
        await session.execute(
            select(
                func.count().filter(is_open),
                func.count().filter(is_open, Lead.score == "hot"),
                func.count().filter(Lead.created_at >= day_start, Lead.created_at < day_end),
                func.count().filter(Lead.stage == "won", Lead.won_at >= day_start),
                func.count().filter(Lead.stage == "won", Lead.won_at >= month_start),
                func.count().filter(Lead.stage == "lost", lost_this_month),
                func.count().filter(is_overdue),
            ).where(Lead.dealer_id == dealer_id)
        )
    ).one()
    totals = Totals(
        open_leads=t[0],
        hot_open=t[1],
        new_today=t[2],
        won_today=t[3],
        won_mtd=t[4],
        lost_mtd=t[5],
        overdue=t[6],
    )

    # ---- pipeline by stage (open stages, fixed order, zeros kept) ----
    by_stage = dict(
        (
            await session.execute(
                select(Lead.stage, func.count())
                .where(Lead.dealer_id == dealer_id, is_open)
                .group_by(Lead.stage)
            )
        ).all()
    )
    pipeline = [StageCount(stage=s, count=by_stage.get(s, 0)) for s in OPEN_STAGES]

    # ---- leads created this month by source ----
    sources = [
        SourceCount(source=src, count=n)
        for src, n in (
            await session.execute(
                select(Lead.source, func.count())
                .where(Lead.dealer_id == dealer_id, Lead.created_at >= month_start)
                .group_by(Lead.source)
                .order_by(func.count().desc(), Lead.source)
            )
        ).all()
    ]

    # ---- oldest overdue follow-ups ----
    overdue_rows = (
        await session.execute(
            select(Lead, Customer.name, User.name)
            .join(Customer, Customer.id == Lead.customer_id)
            .outerjoin(User, User.id == Lead.owner_user_id)
            .where(Lead.dealer_id == dealer_id, is_overdue)
            .order_by(Lead.next_action_at.asc())
            .limit(LIST_LIMIT)
        )
    ).all()
    overdue_leads = [
        OverdueLeadOut(
            lead_id=lead.id,
            customer_name=cname,
            model_interest=lead.model_interest,
            owner_name=oname,
            score=lead.score,
            next_action_at=lead.next_action_at,
        )
        for lead, cname, oname in overdue_rows
    ]

    # ---- Agrodesk Guide routing SLA ----
    since = now - GUIDE_WINDOW
    g = (
        await session.execute(
            select(
                func.count().filter(LeadRoute.status == "pending"),
                func.count().filter(
                    LeadRoute.status == "pending", LeadRoute.sla_due_at <= now + GUIDE_DUE_SOON
                ),
                func.count().filter(LeadRoute.created_at >= since),
                func.count().filter(
                    LeadRoute.created_at >= since, LeadRoute.responded_at.is_not(None)
                ),
                func.count().filter(LeadRoute.created_at >= since, LeadRoute.status == "re_routed"),
            ).where(LeadRoute.dealer_id == dealer_id)
        )
    ).one()
    resolved = g[3] + g[4]
    guide = GuideStats(
        pending=g[0],
        due_soon=g[1],
        received_30d=g[2],
        responded_30d=g[3],
        rerouted_away_30d=g[4],
        # Only routes that were answered or lost count; pending ones are still in play.
        response_rate_30d=round(g[3] / resolved, 2) if resolved else None,
    )
    guide_rows = (
        await session.execute(
            select(LeadRoute, Lead, Customer.name)
            .join(Lead, Lead.id == LeadRoute.lead_id)
            .join(Customer, Customer.id == Lead.customer_id)
            .where(LeadRoute.dealer_id == dealer_id, LeadRoute.status == "pending")
            .order_by(LeadRoute.sla_due_at.asc())
            .limit(LIST_LIMIT)
        )
    ).all()
    guide_leads = [
        GuideLeadOut(
            lead_id=lead.id,
            customer_name=cname,
            model_interest=lead.model_interest,
            sla_due_at=route.sla_due_at,
        )
        for route, lead, cname in guide_rows
    ]

    # ---- per-staff activity ----
    open_by_user = dict(
        (
            await session.execute(
                select(Lead.owner_user_id, func.count())
                .where(Lead.dealer_id == dealer_id, is_open, Lead.owner_user_id.is_not(None))
                .group_by(Lead.owner_user_id)
            )
        ).all()
    )
    overdue_by_user = dict(
        (
            await session.execute(
                select(Lead.owner_user_id, func.count())
                .where(Lead.dealer_id == dealer_id, is_overdue, Lead.owner_user_id.is_not(None))
                .group_by(Lead.owner_user_id)
            )
        ).all()
    )
    task_rows = (
        await session.execute(
            select(
                Task.user_id,
                func.count().filter(Task.status == "pending", Task.due_at < day_end),
                func.count().filter(
                    Task.status == "done",
                    Task.completed_at >= day_start,
                    Task.completed_at < day_end,
                ),
            )
            .where(Task.dealer_id == dealer_id)
            .group_by(Task.user_id)
        )
    ).all()
    tasks_by_user = {uid: (due, done) for uid, due, done in task_rows}
    users = (
        await session.scalars(
            select(User)
            .where(User.dealer_id == dealer_id, User.active.is_(True))
            .order_by(case((User.role == "owner", 0), else_=1), User.name)
        )
    ).all()
    staff = [
        StaffRow(
            user_id=u.id,
            name=u.name,
            role=u.role,
            open_leads=open_by_user.get(u.id, 0),
            overdue=overdue_by_user.get(u.id, 0),
            due_today=tasks_by_user.get(u.id, (0, 0))[0],
            done_today=tasks_by_user.get(u.id, (0, 0))[1],
        )
        for u in users
    ]

    att = await maintenance_service.attention(session, dealer_id, now)
    return DashboardOut(
        dealer_name=dealer.name,
        day=day,
        generated_at=now,
        totals=totals,
        pipeline=pipeline,
        sources_mtd=sources,
        overdue_leads=overdue_leads,
        guide=guide,
        guide_leads=guide_leads,
        staff=staff,
        attention=AttentionOut(**att.__dict__),
    )


ALL_STAGES = (*OPEN_STAGES, *CLOSED_STAGES)


async def conversion_funnel(
    session: AsyncSession,
    dealer_id: UUID,
    period_days: int | None = None,
    now: datetime | None = None,
) -> ConversionFunnelOut:
    """Lead conversion funnel: counts per stage and win rate for a period."""
    now = now or datetime.now(UTC)
    q = select(Lead.stage, func.count()).where(Lead.dealer_id == dealer_id)
    if period_days is not None:
        cutoff = now - timedelta(days=period_days)
        q = q.where(Lead.created_at >= cutoff)
    rows = dict((await session.execute(q.group_by(Lead.stage))).all())
    stages = [FunnelStage(stage=s, count=rows.get(s, 0)) for s in ALL_STAGES]
    total = sum(s.count for s in stages)
    won = rows.get("won", 0)
    lost = rows.get("lost", 0)
    closed = won + lost
    win_rate = round(won / closed, 3) if closed else None

    # Avg days from creation to won_at for won leads in the period
    avg_q = select(func.avg(func.extract("epoch", Lead.won_at - Lead.created_at) / 86400)).where(
        Lead.dealer_id == dealer_id, Lead.stage == "won", Lead.won_at.is_not(None)
    )
    if period_days is not None:
        avg_q = avg_q.where(Lead.created_at >= now - timedelta(days=period_days))
    avg_raw = await session.scalar(avg_q)
    avg_days = round(float(avg_raw), 1) if avg_raw is not None else None

    return ConversionFunnelOut(
        period_days=period_days,
        total=total,
        stages=stages,
        won=won,
        lost=lost,
        win_rate=win_rate,
        avg_days_to_close=avg_days,
    )


async def source_breakdown(
    session: AsyncSession,
    dealer_id: UUID,
    period_days: int | None = None,
    now: datetime | None = None,
) -> SourceBreakdownOut:
    """Lead count per source for a given period."""
    now = now or datetime.now(UTC)
    q = select(Lead.source, func.count()).where(Lead.dealer_id == dealer_id)
    if period_days is not None:
        cutoff = now - timedelta(days=period_days)
        q = q.where(Lead.created_at >= cutoff)
    rows = (await session.execute(q.group_by(Lead.source).order_by(func.count().desc()))).all()
    sources = [SourceCount(source=src, count=n) for src, n in rows]
    total = sum(s.count for s in sources)
    top = sources[0].source if sources else None
    return SourceBreakdownOut(period_days=period_days, sources=sources, total=total, top_source=top)
