"""Celery wrappers. Logic lives in app.services.maintenance_service."""

import asyncio

from app.jobs.celery_app import celery_app
from app.services import maintenance_service


@celery_app.task(
    name="app.jobs.maintenance.expire_reservations",
    autoretry_for=(Exception,),
    max_retries=3,
    default_retry_delay=300,
)
def expire_reservations() -> dict:
    return asyncio.run(maintenance_service.expire_reservations())


@celery_app.task(
    name="app.jobs.maintenance.sweep_orphan_media",
    autoretry_for=(Exception,),
    max_retries=2,
    default_retry_delay=600,
)
def sweep_orphan_media() -> dict:
    return asyncio.run(maintenance_service.sweep_orphan_media())
