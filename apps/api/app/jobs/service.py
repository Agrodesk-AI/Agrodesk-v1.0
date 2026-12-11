"""Celery wrapper. Logic lives in app.services.service_job_service."""

import asyncio

from app.jobs.celery_app import celery_app
from app.services import service_job_service


@celery_app.task(
    name="app.jobs.service.send_service_reminders",
    autoretry_for=(Exception,),
    max_retries=3,
    default_retry_delay=60,
)
def send_service_reminders() -> dict:
    return asyncio.run(service_job_service.send_service_reminders())
