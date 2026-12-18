"""Subsidy rules engine (KM-04).

Evaluates farmer eligibility against scheme criteria. Always returns
guidance, never an approval or guarantee.

Criteria keys checked (all optional in a scheme's criteria dict):
  max_land_ha  — farmer's landholding must be ≤ this
  min_land_ha  — farmer's landholding must be ≥ this
  states       — list of state codes; farmer's state must be in list
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.farmer import Farmer
from app.models.location import District, State, Tehsil
from app.models.subsidy import SubsidyScheme

GUIDANCE_DISCLAIMER = (
    "This is general guidance based on publicly available scheme information. "
    "It is not an approval, guarantee or official eligibility determination. "
    "Please contact your nearest agriculture office or Common Service Centre "
    "for official application and verification."
)


@dataclass(frozen=True)
class SchemeMatch:
    scheme_id: str
    name: str
    name_local: str | None
    category: str
    summary: str
    benefit_text: str
    source_url: str | None
    source_name: str
    match: str  # "likely_eligible" | "may_be_eligible" | "check_details"


@dataclass(frozen=True)
class SubsidyGuidance:
    matches: list[SchemeMatch]
    disclaimer: str
    farmer_state: str | None
    checked_at: str


async def _farmer_state_code(session: AsyncSession, farmer: Farmer) -> str | None:
    row = await session.execute(
        select(State.name)
        .join(District, District.state_id == State.id)
        .join(Tehsil, Tehsil.district_id == District.id)
        .where(Tehsil.id == farmer.tehsil_id)
    )
    return row.scalar_one_or_none()


def _evaluate(criteria: dict, *, land_ha: float | None, state_code: str | None) -> str:
    """Return match level: likely_eligible, may_be_eligible, or check_details."""
    hard_fail = False

    if "max_land_ha" in criteria and land_ha is not None:
        if land_ha > criteria["max_land_ha"]:
            hard_fail = True

    if "min_land_ha" in criteria and land_ha is not None:
        if land_ha < criteria["min_land_ha"]:
            hard_fail = True

    if "states" in criteria and state_code is not None:
        if state_code not in criteria["states"]:
            hard_fail = True

    if hard_fail:
        return "check_details"

    if not criteria:
        return "may_be_eligible"

    has_enough_data = (land_ha is not None) if ("max_land_ha" in criteria or "min_land_ha" in criteria) else True
    if has_enough_data:
        return "likely_eligible"

    return "may_be_eligible"


async def check_eligibility(
    session: AsyncSession,
    farmer: Farmer,
    *,
    land_ha: float | None = None,
    category: str | None = None,
) -> SubsidyGuidance:
    """Check which active schemes a farmer may be eligible for."""
    today = date.today()
    state_name = await _farmer_state_code(session, farmer)

    q = select(SubsidyScheme).where(SubsidyScheme.is_active.is_(True))
    if category:
        q = q.where(SubsidyScheme.category == category)
    schemes = (await session.scalars(q)).all()

    matches: list[SchemeMatch] = []
    for s in schemes:
        if s.valid_until and s.valid_until < today:
            continue
        # Central schemes apply everywhere; state schemes need matching state
        if s.scope != "central" and state_name:
            scheme_state = s.scope
            # shortcut: compare scheme scope against farmer's state via state_id
            if s.state_id:
                farmer_state = await session.execute(
                    select(State.id)
                    .join(District, District.state_id == State.id)
                    .join(Tehsil, Tehsil.district_id == District.id)
                    .where(Tehsil.id == farmer.tehsil_id)
                )
                farmer_state_id = farmer_state.scalar_one_or_none()
                if farmer_state_id != s.state_id:
                    continue

        level = _evaluate(s.criteria, land_ha=land_ha, state_code=state_name)
        if level == "check_details" and s.scope != "central":
            continue  # skip irrelevant state schemes

        matches.append(SchemeMatch(
            scheme_id=str(s.id),
            name=s.name,
            name_local=s.name_local,
            category=s.category,
            summary=s.summary,
            benefit_text=s.benefit_text,
            source_url=s.source_url,
            source_name=s.source_name,
            match=level,
        ))

    matches.sort(key=lambda m: (
        0 if m.match == "likely_eligible" else 1 if m.match == "may_be_eligible" else 2
    ))

    return SubsidyGuidance(
        matches=matches,
        disclaimer=GUIDANCE_DISCLAIMER,
        farmer_state=state_name,
        checked_at=datetime.now(UTC).isoformat(),
    )
