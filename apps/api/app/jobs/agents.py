import asyncio

from app.jobs.celery_app import celery_app
from app.services import agent_service, mitra_sequence


# Routed to the `agents` queue (LLM-bound, low concurrency; design §4.2).
@celery_app.task(name="app.jobs.agents.process_pending")
def process_pending() -> dict:
    return asyncio.run(agent_service.process_pending())


@celery_app.task(name="app.jobs.agents.run_sequences")
def run_sequences() -> dict:
    return asyncio.run(mitra_sequence.run_sequences())
