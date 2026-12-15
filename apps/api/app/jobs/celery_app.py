from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "agrodesk",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.jobs.planner",
        "app.jobs.outbox",
        "app.jobs.routing",
        "app.jobs.trust",
        "app.jobs.brief",
        "app.jobs.service",
        "app.jobs.agent",
        "app.jobs.maintenance",
        "app.jobs.recovery",
    ],
)
celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_default_queue="agrodesk",
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)

# Schedule (UTC). IST = UTC + 5:30
celery_app.conf.beat_schedule = {
    "generate-tasks-nightly": {
        "task": "app.jobs.planner.generate_tasks_for_due",
        "schedule": crontab(minute=0, hour=19),
    },
    "check-stale-daily": {
        "task": "app.jobs.planner.check_stale_leads",
        "schedule": crontab(minute=30, hour=20),
    },
    "emit-overdue-hourly": {
        "task": "app.jobs.planner.emit_overdue_alerts",
        "schedule": crontab(minute=35, hour="2-15"),
    },
    # Sweep, not per-lead ETA tasks: survives worker restarts, idempotent, SKIP LOCKED.
    "lead-routing-sla-every-5-minutes": {
        "task": "app.jobs.routing.process_due_routes",
        "schedule": 300.0,
    },
    "trust-recompute-nightly": {  # 02:15 IST
        "task": "app.jobs.trust.recompute_all",
        "schedule": crontab(minute=45, hour=20),
    },
    # Per-dealer brief_time (IST, 15-min steps); claimed once per dealer per day.
    "owner-brief-every-15-minutes": {
        "task": "app.jobs.brief.send_daily_briefs",
        "schedule": crontab(minute="*/15"),
    },
    "service-reminders-daily": {  # 10:00 IST
        "task": "app.jobs.service.send_service_reminders",
        "schedule": crontab(minute=30, hour=4),
    },
    "stock-reservations-expire-nightly": {  # 00:20 IST
        "task": "app.jobs.maintenance.expire_reservations",
        "schedule": crontab(minute=50, hour=18),
    },
    "media-orphan-sweep-nightly": {  # 03:10 IST
        "task": "app.jobs.maintenance.sweep_orphan_media",
        "schedule": crontab(minute=40, hour=21),
    },
    "outbox-process-every-minute": {
        "task": "app.jobs.outbox.process_pending",
        "schedule": 60.0,  # seconds
    },
    "agent-sweep-every-minute": {
        "task": "app.jobs.agent.sweep_unprocessed",
        "schedule": 60.0,
    },
    "recovery-sweep-daily": {  # 09:00 IST = 03:30 UTC
        "task": "app.jobs.recovery.sweep_recovery",
        "schedule": crontab(minute=30, hour=3),
    },
}
