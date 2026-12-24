import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root for `packages`

os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("AGENT_ENQUEUE", "false")  # tests call the agent service directly
# Tests MUST run as the least-privileged app role: a superuser (or BYPASSRLS)
# role skips row-level security and the cross-tenant tests pass vacuously or
# fail. TEST_DATABASE_URL wins over DATABASE_URL so a dev .env can't leak in.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://agrodesk_app:agrodesk_app@localhost:5433/agrodesk_test",
)

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.db import engine
from app.main import app


@pytest_asyncio.fixture(loop_scope="session")
async def truncate_db():
    async with engine.begin() as conn:
        await conn.execute(text("SET LOCAL app.is_platform_admin = 'true'"))
        await conn.execute(
            text(
                "TRUNCATE kb_chunks, kb_documents, dealer_models, tractor_catalogue, "
                "audit_log, agent_runs, outbox, messages, "
                "conversations, job_runs, tasks, "
                "due_payments, customer_dues, "
                "lead_stock_links, stock_photos, "
                "support_case_events, support_cases, "
                "used_stock, service_job_lines, "
                "service_jobs, lead_events, "
                "trust_flags, farmer_badges, farmer_appeals, "
                "moderation_queue, content_reports, "
                "post_helpful, post_replies, posts, "
                "rental_ratings, rental_booking_events, rental_bookings, rental_needs, "
                "equipment_listings, lead_routes, buying_interests, farmer_consents, "
                "leads, consents, customers, farmers, dealer_service_areas, users, accounts, "
                "otp_codes, subsidy_schemes, tehsil_neighbours, villages, tehsils, "
                "districts, states, dealers "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest_asyncio.fixture(loop_scope="session")
async def client(truncate_db):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
