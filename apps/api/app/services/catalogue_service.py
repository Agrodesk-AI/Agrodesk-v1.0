"""Shared tractor catalogue + per-dealer price/offer overlay."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.tractor_catalogue import CATALOGUE
from app.models import DealerModel, TractorCatalogue
from app.schemas.catalogue import SharedTractorOut


async def list_for_dealer(session: AsyncSession, dealer_id: UUID) -> list[dict]:
    """Returns shared catalogue rows joined with this dealer's overlay.
    Expired offers (valid_till < today) are filtered out of the overlay but
    the shared row is still returned (price falls back to None)."""
    today = date.today()
    catalogue_rows = (
        await session.scalars(
            select(TractorCatalogue).order_by(TractorCatalogue.brand, TractorCatalogue.model)
        )
    ).all()
    overlay_rows = (
        await session.scalars(select(DealerModel).where(DealerModel.dealer_id == dealer_id))
    ).all()
    by_cat = {str(o.catalogue_id): o for o in overlay_rows}
    out: list[dict] = []
    for c in catalogue_rows:
        o = by_cat.get(str(c.id))
        expired = o is not None and o.valid_till is not None and o.valid_till < today
        out.append(
            {
                "catalogue_id": str(c.id),
                "brand": c.brand,
                "model": c.model,
                "hp": c.hp,
                "specs": c.specs,
                "price_min": float(o.price_min) if (o and o.price_min and not expired) else None,
                "price_max": float(o.price_max) if (o and o.price_max and not expired) else None,
                "offers": {} if (o is None or expired) else (o.offers or {}),
                "valid_till": (
                    o.valid_till.isoformat()
                    if (o is not None and not expired and o.valid_till is not None)
                    else None
                ),
                "overlay_expired": bool(expired),
            }
        )
    return out


async def upsert_dealer_overlay(
    session: AsyncSession,
    *,
    dealer_id: UUID,
    catalogue_id: UUID,
    price_min: Decimal | None,
    price_max: Decimal | None,
    offers: dict,
    valid_till: date | None,
) -> DealerModel:
    existing = await session.scalar(
        select(DealerModel).where(
            DealerModel.dealer_id == dealer_id,
            DealerModel.catalogue_id == catalogue_id,
        )
    )
    if existing is not None:
        existing.price_min = price_min
        existing.price_max = price_max
        existing.offers = offers or {}
        existing.valid_till = valid_till
        await session.flush()
        return existing
    row = DealerModel(
        dealer_id=dealer_id,
        catalogue_id=catalogue_id,
        price_min=price_min,
        price_max=price_max,
        offers=offers or {},
        valid_till=valid_till,
    )
    session.add(row)
    await session.flush()
    return row


def _shared_tractor(brand: str, model: str, hp: int | None, specs: dict) -> SharedTractorOut:
    drive = specs.get("drive")
    return SharedTractorOut(
        brand=brand,
        model=model,
        hp=hp,
        drive=drive if drive in ("2WD", "4WD") else None,
    )


async def list_shared_models(session: AsyncSession) -> list[SharedTractorOut]:
    """Return shared specifications only, with database rows taking precedence."""
    models = {
        (brand.casefold(), model.casefold()): _shared_tractor(brand, model, hp, specs)
        for brand, model, hp, specs in CATALOGUE
    }
    rows = await session.execute(
        select(
            TractorCatalogue.brand,
            TractorCatalogue.model,
            TractorCatalogue.hp,
            TractorCatalogue.specs,
        )
    )
    for brand, model, hp, specs in rows:
        models[(brand.casefold(), model.casefold())] = _shared_tractor(brand, model, hp, specs)
    return [models[key] for key in sorted(models)]


async def find_shared_models(
    session: AsyncSession, question: str
) -> list[tuple[str, str, int | None]]:
    words = set(re.findall(r"[^\W_]+", question.casefold()))
    horsepower = {
        int(value) for value in re.findall(r"(\d{2})\s*(?:hp|एचपी)\b", question.casefold())
    }
    if not words:
        return []
    matches = []
    for candidate in await list_shared_models(session):
        brand, model, hp = candidate.brand, candidate.model, candidate.hp
        brand_words = set(re.findall(r"[^\W_]+", brand.casefold()))
        model_words = set(re.findall(r"[^\W_]+", model.casefold()))
        model_match = any(word.isdigit() for word in (model_words & words))
        brand_match = brand_words <= words
        hp_match = hp in horsepower
        score = 4 * model_match + 2 * brand_match + hp_match
        if score and (not horsepower or hp_match or model_match):
            matches.append((score, brand, model, hp))
    matches.sort(key=lambda row: (-row[0], row[1], row[2]))
    return [(brand, model, hp) for _, brand, model, hp in matches[:4]]
