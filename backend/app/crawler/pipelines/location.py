"""Tehran neighborhood and municipal district resolution pipeline stage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from backend.app.database.tehran_neighborhoods import TEHRAN_NEIGHBORHOODS
from backend.app.models.neighborhood import Neighborhood
from backend.app.utils.persian_text import normalize_neighborhood_key, normalize_persian_text


@dataclass(frozen=True)
class ResolvedLocation:
    """Resolved canonical geographic values for a Tehran listing."""

    country: str
    province: str
    city: str
    district: Optional[str]
    district_number: Optional[int]
    neighborhood_raw: Optional[str]
    neighborhood: Optional[str]
    neighborhood_id: Optional[int]


class LocationResolver:
    """Resolves raw neighborhood names/slugs to canonical Tehran neighborhoods and districts."""

    def __init__(self, db_neighborhoods: Optional[Iterable[Neighborhood]] = None) -> None:
        self._by_slug: dict[str, tuple[Optional[int], str, Optional[str], Optional[int]]] = {}
        self._by_key: dict[str, tuple[Optional[int], str, Optional[str], Optional[int]]] = {}

        # Load curated baseline map (with aliases) first
        for ref in TEHRAN_NEIGHBORHOODS:
            entry = (
                None,
                normalize_persian_text(ref.original_name),
                ref.district_label,
                ref.district_number,
            )
            self._by_slug[ref.slug] = entry
            self._by_key[normalize_neighborhood_key(ref.original_name)] = entry
            for alias in ref.aliases:
                self._by_key[normalize_neighborhood_key(alias)] = entry

        # Override/enrich with live database records (adds neighborhood_id and extra slugs)
        if db_neighborhoods:
            for nb in db_neighborhoods:
                entry = (
                    nb.id,
                    nb.normalized_name,
                    nb.district,
                    nb.district_number,
                )
                if nb.slug:
                    self._by_slug[nb.slug] = entry
                if nb.second_slug:
                    self._by_slug[nb.second_slug] = entry
                key = normalize_neighborhood_key(nb.original_name)
                existing = self._by_key.get(key)
                # Keep curated district if DB row doesn't have one yet
                if existing and not nb.district and existing[2]:
                    entry = (nb.id, nb.normalized_name, existing[2], existing[3])
                self._by_key[key] = entry

    def resolve(
        self,
        *,
        city: Optional[str],
        neighborhood_raw: Optional[str],
        neighborhood_slug: Optional[str] = None,
    ) -> ResolvedLocation:
        norm_city = normalize_persian_text(city or "تهران") or "تهران"
        norm_nb = normalize_persian_text(neighborhood_raw or "") or None

        match = None
        if neighborhood_slug and neighborhood_slug in self._by_slug:
            match = self._by_slug[neighborhood_slug]
        if match is None and neighborhood_raw:
            key = normalize_neighborhood_key(neighborhood_raw)
            match = self._by_key.get(key)
        # If slug matched a DB entry without district, check Persian name alias too
        if match is not None and match[2] is None and neighborhood_raw:
            alias_match = self._by_key.get(normalize_neighborhood_key(neighborhood_raw))
            if alias_match is not None and alias_match[2] is not None:
                match = (
                    match[0] or alias_match[0],
                    match[1],
                    alias_match[2],
                    alias_match[3],
                )

        if match is not None:
            nb_id, canon_nb, district, district_num = match
            return ResolvedLocation(
                country="IR",
                province="تهران",
                city=norm_city,
                district=district,
                district_number=district_num,
                neighborhood_raw=neighborhood_raw,
                neighborhood=canon_nb,
                neighborhood_id=nb_id,
            )

        return ResolvedLocation(
            country="IR",
            province="تهران",
            city=norm_city,
            district=None,
            district_number=None,
            neighborhood_raw=neighborhood_raw,
            neighborhood=norm_nb,
            neighborhood_id=None,
        )
