"""Owner's daily WhatsApp brief (design v1 §3.5 `send_daily_brief`).

The brief goes out as an approved WhatsApp template: it is business-initiated,
so a free-form session message is not allowed. Variables are computed from the
dashboard; the body text below is what we submit to the BSP for approval and
what the in-app preview renders, so the two never drift apart.

Sweep every 15 min: a dealer whose IST `brief_time` has passed today gets one
brief per active owner, claimed in `job_runs` (scope = dealer) so restarts and
overlapping ticks never double-send. A brief that is more than SEND_WINDOW late
is skipped (yesterday's numbers at 6 pm help nobody).
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.business_hours import IST
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Dealer, JobRun, Lead, User
from app.schemas.dashboard import DashboardOut
from app.security.tenant import set_tenant_context
from app.services import dashboard_service, outbox_service

TEMPLATE_NAME = "owner_daily_brief_v1"
JOB_NAME = "send_daily_brief"
SEND_WINDOW = timedelta(hours=3)

# Template bodies, {{n}} placeholders in BSP order. Needs native-speaker review
# (hi/mr) before submission.
TEMPLATES: dict[str, str] = {
    "en": (
        "Good morning {{1}} — {{2}}\n"
        "New leads yesterday: {{3}}\n"
        "Open: {{4}} ({{5}} hot)\n"
        "Overdue follow-ups: {{6}}\n"
        "Agrodesk Guide waiting: {{7}}\n"
        "Won this month: {{8}}\n"
        "First call today: {{9}}\n"
        "Needs attention: {{10}}"
    ),
    "hi": (
        "सुप्रभात {{1}} — {{2}}\n"
        "कल नई लीड: {{3}}\n"
        "खुली लीड: {{4}} ({{5}} हॉट)\n"
        "बकाया फॉलो-अप: {{6}}\n"
        "Agrodesk Guide प्रतीक्षा में: {{7}}\n"
        "इस महीने जीते: {{8}}\n"
        "आज पहला कॉल: {{9}}\n"
        "ध्यान दें: {{10}}"
    ),
    "mr": (
        "सुप्रभात {{1}} — {{2}}\n"
        "काल नवीन लीड: {{3}}\n"
        "उघड्या लीड: {{4}} ({{5}} हॉट)\n"
        "थकलेले फॉलो-अप: {{6}}\n"
        "Agrodesk Guide प्रतीक्षेत: {{7}}\n"
        "या महिन्यात जिंकले: {{8}}\n"
        "आजचा पहिला कॉल: {{9}}\n"
        "लक्ष द्या: {{10}}"
    ),
}
NOTHING_DUE = {"en": "nothing overdue", "hi": "कुछ बकाया नहीं", "mr": "काही थकलेले नाही"}
ALL_CLEAR = {"en": "all clear", "hi": "सब ठीक", "mr": "सर्व ठीक"}
ATTENTION = {
    "en": {
        "handoffs": "{n} WhatsApp chats",
        "jobs_ready": "{n} jobs ready",
        "dues_overdue": "{n} dues overdue",
        "aged_stock": "{n} tractors 90+ days",
        "stock_opens_24h": "{n} stock links opened",
    },
    "hi": {
        "handoffs": "{n} WhatsApp चैट",
        "jobs_ready": "{n} जॉब तैयार",
        "dues_overdue": "{n} बकाया देय",
        "aged_stock": "{n} ट्रैक्टर 90+ दिन",
        "stock_opens_24h": "{n} स्टॉक लिंक खुले",
    },
    "mr": {
        "handoffs": "{n} WhatsApp चॅट",
        "jobs_ready": "{n} जॉब तयार",
        "dues_overdue": "{n} थकबाकी",
        "aged_stock": "{n} ट्रॅक्टर 90+ दिवस",
        "stock_opens_24h": "{n} स्टॉक लिंक उघडल्या",
    },
}


def attention_text(att, lang: str) -> str:
    """Most urgent first; only non-zero items; fits a BSP variable (<= 60 chars)."""
    lang = _lang(lang)
    if att is None:
        return ALL_CLEAR[lang]
    parts = [
        ATTENTION[lang][k].format(n=getattr(att, k))
        for k in ("handoffs", "jobs_ready", "dues_overdue", "aged_stock", "stock_opens_24h")
        if getattr(att, k)
    ]
    out = ""
    for p in parts:
        nxt = f"{out} · {p}" if out else p
        if len(nxt) > 60:
            break
        out = nxt
    return out or ALL_CLEAR[lang]


def _lang(lang: str | None) -> str:
    return lang if lang in TEMPLATES else "en"


def template_vars(
    dash: DashboardOut, new_yesterday: int, owner_name: str, lang: str
) -> dict[str, str]:
    lang = _lang(lang)
    if dash.overdue_leads:
        first = dash.overdue_leads[0]
        first_call = first.customer_name + (
            f" ({first.model_interest})" if first.model_interest else ""
        )
    else:
        first_call = NOTHING_DUE[lang]
    return {
        "1": owner_name,
        "2": dash.day.strftime("%d %b"),
        "3": str(new_yesterday),
        "4": str(dash.totals.open_leads),
        "5": str(dash.totals.hot_open),
        "6": str(dash.totals.overdue),
        "7": str(dash.guide.pending),
        "8": str(dash.totals.won_mtd),
        "9": first_call[:60],  # BSP variables have length limits
        "10": attention_text(dash.attention, lang),
    }


def render(lang: str, tvars: dict[str, str]) -> str:
    body = TEMPLATES[_lang(lang)]
    for k, v in tvars.items():
        body = body.replace("{{" + k + "}}", v)
    return body


async def _new_yesterday(session, dealer_id: UUID, now: datetime) -> int:
    """Leads created on the previous IST day."""
    _, day_start, _, _ = dashboard_service.ist_bounds(now)
    return await session.scalar(
        select(func.count()).where(
            Lead.dealer_id == dealer_id,
            Lead.created_at >= day_start - timedelta(days=1),
            Lead.created_at < day_start,
        )
    )


async def preview(session, dealer: Dealer, owner_name: str, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    dash = await dashboard_service.build(session, dealer.id, now=now)
    lang = _lang(dealer.default_language)
    tvars = template_vars(dash, await _new_yesterday(session, dealer.id, now), owner_name, lang)
    return {
        "template_name": TEMPLATE_NAME,
        "language": lang,
        "template_vars": tvars,
        "text": render(lang, tvars),
    }


def _is_due(dealer: Dealer, now: datetime) -> bool:
    local = now.astimezone(IST)
    due_at = datetime.combine(local.date(), dealer.brief_time or time(8, 30), tzinfo=IST)
    return due_at <= local < due_at + SEND_WINDOW


async def send_daily_briefs(now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    logical_date = now.astimezone(IST).date()
    queued = skipped = 0

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        dealers = (
            await s.scalars(
                select(Dealer).where(Dealer.status == "active", Dealer.brief_enabled.is_(True))
            )
        ).all()
        due = [d.id for d in dealers if _is_due(d, now)]

    for dealer_id in due:
        async with SessionLocal() as s, s.begin():
            await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
            try:
                async with s.begin_nested():  # savepoint: a lost claim must not abort the tx
                    s.add(
                        JobRun(
                            job_name=JOB_NAME,
                            logical_date=logical_date,
                            scope_id=dealer_id,
                            started_at=now,
                            status="running",
                        )
                    )
            except IntegrityError:
                skipped += 1  # already claimed today
                continue

            dealer = await s.get(Dealer, dealer_id)
            owners = (
                await s.scalars(
                    select(User).where(
                        User.dealer_id == dealer_id, User.role == "owner", User.active.is_(True)
                    )
                )
            ).all()
            sent_to = []
            for owner in owners:
                p = await preview(s, dealer, owner.name, now=now)
                row = await outbox_service.enqueue_to_user(
                    s,
                    dealer_id=dealer_id,
                    user_id=owner.id,
                    template_name=p["template_name"],
                    template_vars={**p["template_vars"], "language": p["language"]},
                    idempotency_key=f"brief:{dealer_id}:{logical_date.isoformat()}:{owner.id}",
                    from_phone=settings.platform_whatsapp_number,
                )
                if row is not None:
                    queued += 1
                    sent_to.append(str(owner.id))
            run = await s.scalar(
                select(JobRun).where(
                    JobRun.job_name == JOB_NAME,
                    JobRun.logical_date == logical_date,
                    JobRun.scope_id == dealer_id,
                )
            )
            run.status = "done"
            run.finished_at = datetime.now(UTC)
            run.payload = {"owners": sent_to}
    return {"status": "done", "dealers_due": len(due), "queued": queued, "skipped": skipped}
