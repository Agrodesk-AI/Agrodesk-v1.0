"""Load bundled public subsidy schemes after importing the LGD directory."""

import asyncio
from datetime import date

from app.core.db import SessionLocal
from app.data.subsidy_schemes import ALL_SCHEMES
from app.models import State, SubsidyScheme
from app.security.tenant import set_tenant_context
from sqlalchemy import select, text

# Map packaged state codes to their names in the imported LGD directory.
STATE_NAMES = {"MH": "Maharashtra"}


async def seed() -> tuple[int, int]:
    added = skipped = 0
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext('subsidy-schemes-seed'))")
        )
        states = {
            name.casefold(): state_id
            for state_id, name in await session.execute(select(State.id, State.name_en))
        }
        existing = set(
            await session.execute(select(SubsidyScheme.scope, SubsidyScheme.name))
        )
        for scheme in ALL_SCHEMES:
            scope, name = scheme["scope"], scheme["name"]
            if (scope, name) in existing:
                continue
            state_id = None
            if scope != "central":
                state_id = states.get(STATE_NAMES[scope].casefold())
                if state_id is None:
                    skipped += 1
                    continue
            fields = dict(scheme)
            for field in ("valid_from", "valid_until"):
                if fields.get(field):
                    fields[field] = date.fromisoformat(fields[field])
            session.add(SubsidyScheme(**fields, state_id=state_id))
            added += 1
    return added, skipped


if __name__ == "__main__":
    added, skipped = asyncio.run(seed())
    print(
        f"Added {added} schemes. Skipped {skipped} because their state is absent from LGD."
    )
