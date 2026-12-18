import asyncio
from uuid import UUID

from app.jobs.celery_app import celery_app
from app.services import agent_service


@celery_app.task(
    name="app.jobs.agent.run_agent",
    autoretry_for=(Exception,),
    max_retries=3,
    default_retry_delay=15,
)
def run_agent(message_id: str) -> dict:
    return asyncio.run(agent_service.run_for_message(UUID(message_id)))


@celery_app.task(name="app.jobs.agent.sweep_unprocessed")
def sweep_unprocessed() -> dict:
    return asyncio.run(agent_service.sweep_unprocessed())


@celery_app.task(
    name="app.jobs.agent.reset_monthly_token_usage",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def reset_monthly_token_usage() -> None:
    asyncio.run(agent_service.reset_monthly_token_usage())
