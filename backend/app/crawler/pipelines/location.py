"""Tehran neighborhood and municipal district resolution pipeline stage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from backend.app.database.tehran_neighborhoods import TEHRAN_NEIGHBORHOODS
from backend.app.models.neighborhood import Neighborhood
from backend.app.utils.persian_text import (
    normalize_neighborhood_exact_key,
    normalize_neighborhood_key,
    normalize_persian_text,
)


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
        self._by_exact_key: dict[str, tuple[Optional[int], str, Optional[str], Optional[int]]] = {}
        self._by_fuzzy_key: dict[str, tuple[Optional[int], str, Optional[str], Optional[int]]] = {}

        # Load curated baseline map (with aliases) first
        for ref in TEHRAN_NEIGHBORHOODS:
            entry = (
                None,
                normalize_persian_text(ref.original_name),
                ref.district_label,
                ref.district_number,
            )
            self._by_slug[ref.slug] = entry
            self._by_exact_key[normalize_neighborhood_exact_key(ref.original_name)] = entry
            fuzzy = normalize_neighborhood_key(ref.original_name)
            if fuzzy not in self._by_fuzzy_key:
                self._by_fuzzy_key[fuzzy] = entry
            for alias in ref.aliases:
                self._by_exact_key[normalize_neighborhood_exact_key(alias)] = entry
                afuzzy = normalize_neighborhood_key(alias)
                if afuzzy not in self._by_fuzzy_key:
                    self._by_fuzzy_key[afuzzy] = entry

        # Override/enrich with live database records (adds neighborhood_id and extra slugs)
        if db_neighborhoods:
            for nb in db_neighborhoods:
                exact_k = normalize_neighborhood_exact_key(nb.original_name)
                fuzzy_k = normalize_neighborhood_key(nb.original_name)
                curated_existing = self._by_exact_key.get(exact_k)
                district = nb.district or (curated_existing[2] if curated_existing else None)
                district_num = (
                    nb.district_number
                    if nb.district_number is not None
                    else (curated_existing[3] if curated_existing else None)
                )
                entry = (nb.id, nb.normalized_name, district, district_num)

                if nb.slug:
                    self._by_slug[nb.slug] = entry
                if nb.second_slug:
                    self._by_slug[nb.second_slug] = entry

                # Never overwrite a district-mapped exact key with an unmapped entry
                prev_exact = self._by_exact_key.get(exact_k)
                if prev_exact is None or prev_exact[2] is None or district is not None:
                    self._by_exact_key[exact_k] = entry

                prev_fuzzy = self._by_fuzzy_key.get(fuzzy_k)
                if prev_fuzzy is None and "(" not in nb.original_name:
                    self._by_fuzzy_key[fuzzy_k] = entry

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
            exact_k = normalize_neighborhood_exact_key(neighborhood_raw)
            match = self._by_exact_key.get(exact_k)
            if match is None and "(" not in neighborhood_raw:
                match = self._by_fuzzy_key.get(normalize_neighborhood_key(neighborhood_raw))

        # If slug matched a DB entry without district, check exact Persian name / alias too
        if match is not None and match[2] is None and neighborhood_raw:
            exact_k = normalize_neighborhood_exact_key(neighborhood_raw)
            alias_match = self._by_exact_key.get(exact_k)
            if alias_match is None and "(" not in neighborhood_raw:
                alias_match = self._by_fuzzy_key.get(normalize_neighborhood_key(neighborhood_raw))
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
