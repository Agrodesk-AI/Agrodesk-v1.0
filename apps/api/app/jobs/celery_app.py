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
        "app.jobs.agents",
    ],
)
celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_default_queue="agrodesk",
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    # LLM-bound agent runs get their own queue + worker pool (design §4.2).
    task_routes={"app.jobs.agents.*": {"queue": "agents"}},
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
    # First reply SLO is 5 min; a 15 s sweep keeps queueing delay small.
    "agents-process-every-15s": {
        "task": "app.jobs.agents.process_pending",
        "schedule": 15.0,
    },
    # Mitra M3: first-reply templates + silent-lead nudges (business hours only).
    "agents-sequences-every-minute": {
        "task": "app.jobs.agents.run_sequences",
        "schedule": 60.0,
    },
    "outbox-process-every-minute": {
        "task": "app.jobs.outbox.process_pending",
        "schedule": 60.0,  # seconds
    },
}
