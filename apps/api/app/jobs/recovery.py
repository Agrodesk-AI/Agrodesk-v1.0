"""Celery task: daily recovery sweep."""

import asyncio
import logging

from app.jobs.celery_app import celery_app

log = logging.getLogger(__name__)


@celery_app.task(
    name="app.jobs.recovery.sweep_recovery",
    autoretry_for=(Exception,),
    max_retries=2,
    default_retry_delay=120,
)
def sweep_recovery() -> dict:
    return asyncio.run(_sweep())


async def _sweep() -> dict:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.core.db import SessionLocal
    from app.models import CustomerDue
    from app.security.tenant import set_tenant_context
    from app.services import recovery_service

    now = datetime.now(UTC)
    stats: dict[str, int] = {}

    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        dues = (
            await session.scalars(
                select(CustomerDue).where(
                    CustomerDue.status == "open",
                    CustomerDue.balance > 0,
                )
            )
        ).all()

        for due in dues:
            action = await recovery_service.process_due(session, due, now)
            stats[action] = stats.get(action, 0) + 1

    log.info("recovery sweep: %d dues, results=%s", len(dues), stats)
    return {"total": len(dues), **stats}
