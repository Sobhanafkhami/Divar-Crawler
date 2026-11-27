"""Idempotent database seeding for sources and Tehran reference neighborhoods."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.logging import get_logger
from backend.app.database.tehran_neighborhoods import TEHRAN_NEIGHBORHOODS
from backend.app.models.neighborhood import Neighborhood
from backend.app.models.source import Source
from backend.app.utils.persian_text import (
    normalize_neighborhood_exact_key,
    normalize_neighborhood_key,
    normalize_persian_text,
)

logger = get_logger(__name__)


async def seed_sources(session: AsyncSession) -> int:
    """Ensure default supported sources exist in the database."""
    created = 0
    defaults = [
        {
            "code": "divar",
            "name": "Divar (دیوار)",
            "base_url": "https://divar.ir",
            "is_active": True,
            "policy_notes": (
                "Permitted public SSR pages only. Strictly obeys robots.txt, "
                "minimum 2.5s delay, no CAPTCHA/auth bypass, no contact scraping."
            ),
            "config_json": {
                "supported_categories": ["apartment_sell"],
                "planned_categories": [
                    "apartment_rent",
                    "apartment_mortgage",
                    "villa_sell",
                    "commercial_sell",
                ],
                "city": "tehran",
            },
        }
    ]
    for item in defaults:
        stmt = select(Source).where(Source.code == item["code"])
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            session.add(Source(**item))
            created += 1
    await session.flush()
    return created


async def seed_tehran_neighborhoods(
    session: AsyncSession,
    extra_divar_places: Optional[list[dict]] = None,
) -> int:
    """Seed curated Tehran neighborhoods across all 22 municipal districts idempotently."""
    created = 0
    existing_stmt = select(Neighborhood).where(Neighborhood.city == "تهران")
    existing_rows = (await session.execute(existing_stmt)).scalars().all()
    by_slug = {row.slug: row for row in existing_rows}

    curated_by_exact = {}
    for ref in TEHRAN_NEIGHBORHOODS:
        curated_by_exact[normalize_neighborhood_exact_key(ref.original_name)] = ref
        for alias in ref.aliases:
            curated_by_exact[normalize_neighborhood_exact_key(alias)] = ref

        if ref.slug not in by_slug:
            nb = Neighborhood(
                country="IR",
                province="تهران",
                city="تهران",
                district=ref.district_label,
                district_number=ref.district_number,
                original_name=ref.original_name,
                normalized_name=normalize_persian_text(ref.original_name),
                slug=ref.slug,
            )
            session.add(nb)
            by_slug[ref.slug] = nb
            created += 1

    # Also update existing unmapped DB rows if an exact curated match now exists
    for existing_nb in existing_rows:
        exact_k = normalize_neighborhood_exact_key(existing_nb.original_name)
        match = curated_by_exact.get(exact_k)
        if match is not None:
            existing_nb.district = match.district_label
            existing_nb.district_number = match.district_number

    if extra_divar_places:
        for place in extra_divar_places:
            if str(place.get("parent")) != "1" or str(place.get("type")) != "4":
                continue
            slug = str(place.get("slug") or "").strip()
            name = str(place.get("name") or "").strip()
            if not slug or not name:
                continue
            exact_k = normalize_neighborhood_exact_key(name)
            curated_match = curated_by_exact.get(exact_k)
            if curated_match is None and "(" not in name:
                curated_match = curated_by_exact.get(normalize_neighborhood_key(name))
            if slug in by_slug:
                existing_nb = by_slug[slug]
                if existing_nb.divar_place_id is None and place.get("id") is not None:
                    existing_nb.divar_place_id = int(place["id"])
                if existing_nb.second_slug is None and place.get("second_slug"):
                    existing_nb.second_slug = str(place["second_slug"])
                continue
            nb = Neighborhood(
                country="IR",
                province="تهران",
                city="تهران",
                district=curated_match.district_label if curated_match else None,
                district_number=curated_match.district_number if curated_match else None,
                original_name=name,
                normalized_name=normalize_persian_text(name),
                slug=slug,
                second_slug=place.get("second_slug"),
                divar_place_id=int(place["id"]) if place.get("id") is not None else None,
            )
            session.add(nb)
            by_slug[slug] = nb
            created += 1

    await session.flush()
    return created


async def seed_all(
    session: AsyncSession,
    extra_divar_places: Optional[list[dict]] = None,
) -> dict[str, int]:
    """Run all idempotent database seeds and commit."""
    sources_added = await seed_sources(session)
    neighborhoods_added = await seed_tehran_neighborhoods(
        session, extra_divar_places=extra_divar_places
    )
    await session.commit()
    logger.info(
        "database_seeded",
        sources_added=sources_added,
        neighborhoods_added=neighborhoods_added,
    )
    return {"sources_added": sources_added, "neighborhoods_added": neighborhoods_added}
