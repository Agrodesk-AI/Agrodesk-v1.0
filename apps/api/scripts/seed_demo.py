"""Seed and serve only the isolated loopback demo. Run python -m scripts.seed_demo."""

import asyncio
import logging
import os
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import uvicorn
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.core.config import settings  # noqa: E402
from app.core.db import SessionLocal, assert_rls_enforced, engine  # noqa: E402
from app.models import Account, Dealer, District, Farmer, State, Tehsil, User  # noqa: E402
from app.schemas.auth import OtpRequestIn  # noqa: E402
from app.security.phone import normalize_phone  # noqa: E402
from app.security.tenant import set_tenant_context  # noqa: E402

OWNER = normalize_phone("9999900001")
FARMER = normalize_phone("9999900002")
DEALER_NAME = "Demo Agrodesk Tractors"


def require_demo_db(env: str, database_url: str) -> None:
    url = make_url(database_url)
    if (
        env != "local"
        or url.host not in {"localhost", "127.0.0.1"}
        or url.database != "agrodesk_local_web"
        or url.query
    ):
        raise RuntimeError("Only the loopback agrodesk_local_web database is supported")


def demo_factory(codes: dict[str, str]) -> Callable[[OtpRequestIn], Callable[[], str]]:
    if (
        set(codes) != {OWNER, FARMER}
        or len(set(codes.values())) != 2
        or not all(
            code.isascii() and code.isdigit() and len(code) == settings.otp_length
            for code in codes.values()
        )
    ):
        raise ValueError("Provide two distinct demo codes of the configured OTP length")

    def choose(body: OtpRequestIn) -> Callable[[], str]:
        try:
            code = codes[normalize_phone(body.phone)]
        except (ValueError, KeyError):
            raise HTTPException(422, "demo_accounts_only") from None
        return lambda: code

    return choose


async def seed() -> None:
    require_demo_db(settings.env, settings.database_url)
    await assert_rls_enforced()
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        now = datetime.now(UTC)
        owner = await session.scalar(select(User).where(User.phone == OWNER))
        farmer = await session.scalar(select(Account).where(Account.phone == FARMER))
        if owner or farmer:
            if (
                owner
                and farmer
                and owner.role == "owner"
                and owner.active
                and await session.scalar(
                    select(Dealer.id).where(
                        Dealer.id == owner.dealer_id, Dealer.name == DEALER_NAME
                    )
                )
                and await session.scalar(
                    select(Farmer.id).where(
                        Farmer.account_id == farmer.id, Farmer.display_name == "Demo Farmer"
                    )
                )
            ):
                return
            raise RuntimeError("Conflicting demo profiles")
        if await session.scalar(select(Account.id).limit(1)) or await session.scalar(
            select(User.id).limit(1)
        ):
            raise RuntimeError("Use an empty demo database")

        state = State(id=900001, name_en="Demo State")
        session.add(state)
        await session.flush()
        district = District(id=900002, state_id=state.id, name_en="Demo District")
        session.add(district)
        await session.flush()
        tehsil = Tehsil(id=900003, district_id=district.id, name_en="Demo Tehsil")
        dealer = Dealer(
            name=DEALER_NAME,
            verified_at=now,
            onboarding_completed_at=now,
            default_language="en",
            district=district.name_en,
            state=state.name_en,
        )
        farmer = Account(phone=FARMER, dob=date(1990, 1, 1), age_verified_at=now)
        staff = Account(phone=OWNER, dob=date(1990, 1, 1), age_verified_at=now)
        session.add_all([tehsil, dealer, farmer, staff])
        await session.flush()
        session.add_all(
            [
                User(
                    dealer_id=dealer.id,
                    account_id=staff.id,
                    name="Demo Owner",
                    phone=OWNER,
                    role="owner",
                    active=True,
                ),
                Farmer(
                    account_id=farmer.id,
                    display_name="Demo Farmer",
                    language="en",
                    tehsil_id=tehsil.id,
                ),
            ]
        )


async def main() -> None:
    from app.main import app
    from app.routers.auth import otp_factory

    if settings.sms_provider != "fake" or settings.allow_rls_bypass_role:
        raise RuntimeError("Demo requires fake SMS and enforced RLS")
    factory = demo_factory(
        {
            OWNER: os.environ["E2E_OWNER_FIXED_CODE"],
            FARMER: os.environ["E2E_FARMER_FIXED_CODE"],
        }
    )
    await seed()
    logging.getLogger("sms.fake").disabled = True
    app.dependency_overrides[otp_factory] = factory
    try:
        await uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=int(os.getenv("DEMO_PORT", "8000")),
                access_log=False,
                log_config=None,
            )
        ).serve()
    finally:
        app.dependency_overrides.pop(otp_factory, None)
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
