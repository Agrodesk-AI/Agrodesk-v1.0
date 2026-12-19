"""Munshi routes an owner question to a fixed, dealer-scoped reporting operation."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import TypedDict, cast
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from packages.llm import LLMError, get_llm_provider
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.guards import injection_reason
from app.agent.munshi_v1 import SYSTEM_PROMPT, TOPIC_SCHEMA, TOPICS
from app.core.business_hours import IST
from app.core.config import settings
from app.models import Dealer, Lead, ServiceJob
from app.schemas.munshi import MunshiAnswerOut, MunshiTopic
from app.services import dashboard_service, dues_service, usage_ledger, user_service

_HINTS: tuple[tuple[MunshiTopic, re.Pattern[str]], ...] = (
    ("overdue", re.compile(r"\boverdue\b|past[- ]due|थकीत|बकाया", re.I)),
    (
        "leads_this_week",
        re.compile(
            r"leads?.{0,30}(?:this|current) week|(?:this|current) week.{0,30}leads?"
            r"|इस हफ्ते.{0,20}लीड|या आठवड्यात.{0,20}लीड",
            re.I,
        ),
    ),
    ("staff_workload", re.compile(r"\bbusiest\b|staff.{0,15}workload|कर्मचारी.{0,20}काम", re.I)),
    ("service_jobs", re.compile(r"service jobs?|workshop jobs?|वर्कशॉप|कार्यशाळा", re.I)),
    ("dues", re.compile(r"\bdues\b|outstanding balances?|बाकी रक्कम", re.I)),
)
_SENSITIVE = re.compile(
    r"\b(?:phone numbers?|emails?|addresses?|customer names?|other dealers?|another dealer"
    r"|last week|last month|last year|specific customer|all dealers)\b|@|\d{8,}",
    re.I,
)
_REPORT_WORDS = frozenset(
    "active assigned balance balances busiest busy calendar complete count current due dues "
    "follow followups incoming job jobs lead leads many open outstanding overdue pending "
    "pickup ready received service staff tasks this today week work workload workshop".split()
)
_UNSUPPORTED = (
    "Ask me about overdue work, this week's leads, current staff workload, "
    "service jobs or outstanding dues."
)

Facts = dict[str, int | str | list[str]]


class MunshiState(TypedDict, total=False):
    question: str
    topic: MunshiTopic | None
    budget_exceeded: bool
    result: MunshiAnswerOut


def _answered(topic: MunshiTopic, answer: str, facts: Facts) -> MunshiAnswerOut:
    return MunshiAnswerOut(status="answered", topic=topic, answer=answer, facts=facts)


async def _overdue(session: AsyncSession, dealer_id: UUID) -> MunshiAnswerOut:
    dashboard = await dashboard_service.build(session, dealer_id)
    past_due_leads = dashboard.totals.overdue
    past_due_balances = dashboard.attention.dues_overdue if dashboard.attention else 0
    overdue_jobs = (
        await session.scalar(
            select(func.count())
            .select_from(ServiceJob)
            .where(
                ServiceJob.dealer_id == dealer_id,
                ServiceJob.promised_at < datetime.now(UTC),
                ServiceJob.status.in_(("open", "in_progress", "ready")),
            )
        )
        or 0
    )
    return _answered(
        "overdue",
        f"Overdue: {past_due_leads} lead follow-ups, {overdue_jobs} workshop jobs, "
        f"and {past_due_balances} customer balances.",
        {
            "overdue_leads": past_due_leads,
            "overdue_jobs": overdue_jobs,
            "overdue_dues": past_due_balances,
        },
    )


async def _leads_this_week(session: AsyncSession, dealer_id: UUID) -> MunshiAnswerOut:
    now = datetime.now(UTC)
    local = now.astimezone(IST)
    monday = (local - timedelta(days=local.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    count = (
        await session.scalar(
            select(func.count())
            .select_from(Lead)
            .where(Lead.dealer_id == dealer_id, Lead.created_at >= monday, Lead.created_at <= now)
        )
        or 0
    )
    return _answered("leads_this_week", f"{count} leads received this week.", {"lead_count": count})


async def _staff_workload(session: AsyncSession, dealer_id: UUID) -> MunshiAnswerOut:
    staff = await user_service.list_staff(session, dealer_id)
    workload = [(member.name, sum(counts.values())) for member, counts in staff if member.active]
    maximum = max((count for _, count in workload), default=0)
    if maximum == 0:
        return _answered(
            "staff_workload", "No active staff have assigned work.", {"assigned_work": 0}
        )
    names = sorted({name for name, count in workload if count == maximum}, key=str.casefold)
    return _answered(
        "staff_workload",
        f"{', '.join(names)} {'has' if len(names) == 1 else 'have'} the highest workload, "
        f"with {maximum} assigned items each.",
        {"staff": names, "assigned_work": maximum},
    )


async def _service_jobs(session: AsyncSession, dealer_id: UUID) -> MunshiAnswerOut:
    rows = await session.execute(
        select(ServiceJob.status, func.count())
        .where(
            ServiceJob.dealer_id == dealer_id,
            ServiceJob.status.in_(("open", "in_progress", "ready")),
        )
        .group_by(ServiceJob.status)
    )
    counts = dict(rows.all())
    active = sum(counts.values())
    ready = counts.get("ready", 0)
    return _answered(
        "service_jobs",
        f"{active} active workshop jobs, including {ready} ready for pickup.",
        {"active_jobs": active, "ready_jobs": ready},
    )


async def _dues(session: AsyncSession, dealer_id: UUID) -> MunshiAnswerOut:
    totals = await dues_service.summary(session, dealer_id)
    overdue = f"{totals['overdue']:.2f}"
    outstanding = f"{totals['outstanding']:.2f}"
    return _answered(
        "dues",
        f"The outstanding balance is ₹{outstanding}. Of that, ₹{overdue} is overdue.",
        {"outstanding": outstanding, "overdue": overdue},
    )


_TOOLS: dict[MunshiTopic, Callable[[AsyncSession, UUID], Awaitable[MunshiAnswerOut]]] = {
    "overdue": _overdue,
    "leads_this_week": _leads_this_week,
    "staff_workload": _staff_workload,
    "service_jobs": _service_jobs,
    "dues": _dues,
}


def build_graph(session: AsyncSession, dealer_id: UUID):
    async def choose(state: MunshiState) -> MunshiState:
        question = state["question"]
        if injection_reason(question) or _SENSITIVE.search(question):
            return {"topic": None}
        for label, hint in _HINTS:
            if hint.search(question):
                return {"topic": label}

        report_words = [
            word for word in re.findall(r"[a-z]+", question.lower()) if word in _REPORT_WORDS
        ]
        if not report_words:
            return {"topic": None}
        ledger, allowed = await usage_ledger.check_usage(session, dealer_id, "agent_tokens")
        if not allowed:
            return {"budget_exceeded": True}
        try:
            result = await get_llm_provider().complete_json(
                model=settings.agent_model_cheap,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": " ".join(report_words)}],
                schema=TOPIC_SCHEMA,
            )
        except LLMError:
            return {"topic": None}
        usage_ledger.record_usage(ledger, result.tokens_in + result.tokens_out)
        topic = result.data.get("topic")
        return {"topic": cast(MunshiTopic, topic) if topic in TOPICS else None}

    async def answer(state: MunshiState) -> MunshiState:
        topic = state.get("topic")
        if state.get("budget_exceeded"):
            result = MunshiAnswerOut(
                status="budget_exceeded",
                answer="This dealer's monthly agent token budget is reached.",
            )
        elif topic is None:
            result = MunshiAnswerOut(status="unsupported", answer=_UNSUPPORTED)
        else:
            result = await _TOOLS[topic](session, dealer_id)
        return {"result": result}

    graph = StateGraph(MunshiState)
    graph.add_node("choose_report", choose)
    graph.add_node("answer_from_report", answer)
    graph.add_edge(START, "choose_report")
    graph.add_edge("choose_report", "answer_from_report")
    graph.add_edge("answer_from_report", END)
    return graph.compile()


async def ask(session: AsyncSession, dealer_id: UUID, question: str) -> MunshiAnswerOut:
    dealer = await session.get(Dealer, dealer_id)
    if not settings.munshi_enabled or dealer is None or not dealer.agent_enabled:
        return MunshiAnswerOut(status="disabled", answer="Munshi is switched off for this dealer.")
    graph = build_graph(session, dealer_id)
    state = await graph.ainvoke({"question": question})
    return cast(MunshiAnswerOut, state["result"])
