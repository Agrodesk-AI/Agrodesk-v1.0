"""Celery wrapper. Logic lives in app.services.brief_service."""

import asyncio

from app.jobs.celery_app import celery_app
from app.services import brief_service


@celery_app.task(
    name="app.jobs.brief.send_daily_briefs",
    autoretry_for=(Exception,),
    max_retries=3,
    default_retry_delay=60,
)
def send_daily_briefs() -> dict:
    return asyncio.run(brief_service.send_daily_briefs())
