"""HTML/JSON-LD/SSR parser for Divar public browse and detail pages."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from bs4 import BeautifulSoup

from backend.app.crawler.base import (
    AccessRestrictedError,
    DiscoveredListingRef,
    EmptySSRShellError,
    PageFetchResult,
    RawListingRecord,
)
from backend.app.utils.jalali import parse_divar_published_at
from backend.app.utils.persian_text import normalize_persian_text

_PRELOADED_STATE_RE = re.compile(
    r"window\.__PRELOADED_STATE__\s*=\s*(\{.*?\})\s*;?\s*</script>", re.DOTALL
)
_TOKEN_FROM_URL_RE = re.compile(r"/v/(?:[^/]+/)?([A-Za-z0-9_-]{6,16})/?$")


class DivarParser:
    """Extracts structured data from Divar SSR HTML without calling private endpoints."""

    @staticmethod
    def extract_jsonld_blocks(html: str) -> list[Any]:
        """Parse all <script type='application/ld+json'> blocks cleanly."""
        soup = BeautifulSoup(html, "lxml")
        blocks: list[Any] = []
        for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw = (tag.string or tag.get_text() or "").strip()
            if not raw:
                continue
            try:
                blocks.append(json.loads(raw))
            except json.JSONDecodeError:
                continue
        return blocks

    @staticmethod
    def extract_preloaded_state(html: str) -> dict[str, Any]:
        """Extract window.__PRELOADED_STATE__ JSON dictionary if present."""
        match = _PRELOADED_STATE_RE.search(html)
        if not match:
            return {}
        try:
            data = json.loads(match.group(1))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    @staticmethod
    def extract_token_from_url(url: str) -> Optional[str]:
        match = _TOKEN_FROM_URL_RE.search(url.rstrip("/"))
        return match.group(1) if match else None

    def parse_browse_page(
        self, html: str, page_number: int, page_url: str
    ) -> PageFetchResult:
        """Parse a Divar browse SSR page (e.g. /s/tehran/buy-apartment) into listing refs."""
        state = self.extract_preloaded_state(html)
        nb = state.get("nb", {}) if isinstance(state, dict) else {}

        if nb.get("hasSSRUnauthorizedError"):
            raise AccessRestrictedError(
                f"Browse page SSR returned hasSSRUnauthorizedError=true at {page_url}"
            )

        refs_by_id: dict[str, DiscoveredListingRef] = {}

        # 1. Primary structured source: JSON-LD Apartment array
        for block in self.extract_jsonld_blocks(html):
            if not isinstance(block, list):
                continue
            for item in block:
                if not isinstance(item, dict):
                    continue
                url = str(item.get("url") or "").strip()
                token = self.extract_token_from_url(url)
                if not token:
                    continue
                web_info = item.get("web_info") or {}
                geo = item.get("geo") or {}
                floor_size = item.get("floorSize") or {}
                lat = self._to_float(geo.get("latitude"))
                lon = self._to_float(geo.get("longitude"))
                refs_by_id[token] = DiscoveredListingRef(
                    listing_id=token,
                    url=url,
                    title=item.get("name") or web_info.get("title"),
                    neighborhood_raw=web_info.get("district_persian"),
                    area_hint=str(floor_size.get("value")) if floor_size.get("value") else None,
                    rooms_hint=str(item.get("numberOfRooms")) if item.get("numberOfRooms") else None,
                    latitude=lat,
                    longitude=lon,
                )

        # 2. Supplementary tokens from __PRELOADED_STATE__.nb.listWidgets
        list_widgets = nb.get("listWidgets") or []
        for widget in list_widgets:
            if not isinstance(widget, dict):
                continue
            # Check direct widget dto/token
            dto_data = (widget.get("dto") or {}).get("data") or {}
            tok = dto_data.get("token")
            if isinstance(tok, str) and tok and tok not in refs_by_id:
                refs_by_id[tok] = DiscoveredListingRef(
                    listing_id=tok,
                    url=f"https://divar.ir/v/{tok}",
                    title=dto_data.get("title"),
                )
            # Check actionLog tokens array observed in Divar SSR
            info = (
                (widget.get("actionLog") or {})
                .get("server_side_info", {})
                .get("info", {})
            )
            for t in info.get("tokens") or []:
                if isinstance(t, str) and t and t not in refs_by_id:
                    refs_by_id[t] = DiscoveredListingRef(
                        listing_id=t,
                        url=f"https://divar.ir/v/{t}",
                    )

        # 3. BeautifulSoup fallback for <a href="/v/...">
        if not refs_by_id:
            soup = BeautifulSoup(html, "lxml")
            for a_tag in soup.find_all("a", href=True):
                href = str(a_tag["href"])
                if "/v/" not in href:
                    continue
                full_url = href if href.startswith("http") else f"https://divar.ir{href}"
                tok = self.extract_token_from_url(full_url)
                if tok and tok not in refs_by_id:
                    refs_by_id[tok] = DiscoveredListingRef(
                        listing_id=tok,
                        url=full_url,
                        title=a_tag.get_text(" ", strip=True) or None,
                    )

        seo_title = (nb.get("seoDetails") or {}).get("title")
        is_empty_shell = len(refs_by_id) == 0 and len(list_widgets) == 0 and seo_title is None
        pagination_has_more = bool((nb.get("pagination") or {}).get("hasMore", False))

        return PageFetchResult(
            page_number=page_number,
            page_url=page_url,
            refs=list(refs_by_id.values()),
            has_next_page=pagination_has_more and not is_empty_shell,
            is_empty_ssr_shell=is_empty_shell,
        )

    def parse_detail_page(
        self,
        html: str,
        source_url: str,
        fallback_ref: Optional[DiscoveredListingRef] = None,
        category: str = "apartment_sell",
    ) -> RawListingRecord:
        """Parse a Divar listing detail SSR page into a RawListingRecord."""
        state = self.extract_preloaded_state(html)
        cp = state.get("currentPost", {}) if isinstance(state, dict) else {}
        if cp.get("hasSSRUnauthorizedError"):
            raise AccessRestrictedError(
                f"Detail page SSR returned hasSSRUnauthorizedError=true at {source_url}"
            )

        post = cp.get("post") or {}
        jsonld_apt = self._find_apartment_jsonld(html)

        sections = post.get("sections") or {}
        if isinstance(sections, list):
            sections = {
                s.get("section_name", f"SEC_{i}"): s.get("widgets", [])
                for i, s in enumerate(sections)
                if isinstance(s, dict)
            }

        has_post_token = bool(str(post.get("token") or "").strip())
        has_sections_data = bool(
            isinstance(sections, dict)
            and (sections.get("LIST_DATA") or sections.get("DESCRIPTION"))
        )
        if not has_post_token and not has_sections_data and jsonld_apt is None:
            raise EmptySSRShellError(
                f"Detail page returned an empty SPA shell without SSR listing data: {source_url}"
            )

        listing_id = (
            str(post.get("token") or "").strip()
            or (fallback_ref.listing_id if fallback_ref else None)
            or self.extract_token_from_url(source_url)
            or ""
        )

        webengage = post.get("webengage") or {}
        seo = post.get("seo") or {}
        web_info = seo.get("webInfo") or (jsonld_apt.get("web_info") if jsonld_apt else {}) or {}

        title = web_info.get("title") or (jsonld_apt.get("name") if jsonld_apt else None)
        if not title and fallback_ref:
            title = fallback_ref.title

        city = web_info.get("city_persian") or (post.get("city") or {}).get("name") or "تهران"
        neighborhood_raw = web_info.get("district_persian") or (
            fallback_ref.neighborhood_raw if fallback_ref else None
        )
        neighborhood_slug = webengage.get("district")

        # Title & Published Timestamp
        published_at_raw: Optional[str] = None
        for widget in sections.get("TITLE", []):
            wt, data = self._widget_type_and_data(widget)
            if wt == "LEGEND_TITLE_ROW" and not title:
                title = data.get("title")
            elif wt == "EXPANDABLE_SECTION":
                for sub in data.get("widget_list", []):
                    sub_data = sub.get("data") or {}
                    text = sub_data.get("text")
                    if isinstance(text, str) and "انتشار" in text:
                        published_at_raw = text
                        break

        published_at = parse_divar_published_at(published_at_raw)

        # Description (PII sanitization happens in Phase 4 pipeline; never touch contact widgets)
        description: Optional[str] = None
        for widget in sections.get("DESCRIPTION", []):
            wt, data = self._widget_type_and_data(widget)
            if wt == "DESCRIPTION_ROW" and data.get("text"):
                description = str(data["text"])
                break
        if not description and jsonld_apt and jsonld_apt.get("description"):
            description = str(jsonld_apt["description"])

        # LIST_DATA: area, year, bedrooms, prices, floor, features
        area_raw: Optional[str] = None
        construction_year_raw: Optional[str] = None
        bedrooms_raw: Optional[str] = None
        price_raw: Optional[str] = None
        price_per_sqm_raw: Optional[str] = None
        floor_raw: Optional[str] = None
        elevator: Optional[bool] = None
        parking: Optional[bool] = None
        storage: Optional[bool] = None
        balcony: Optional[bool] = None
        extra_attributes: dict[str, str] = {}

        for widget in sections.get("LIST_DATA", []):
            wt, data = self._widget_type_and_data(widget)
            if wt == "GROUP_INFO_ROW":
                for item in data.get("items", []):
                    k = normalize_persian_text(str(item.get("title") or ""))
                    v = str(item.get("value") or "").strip()
                    if not v:
                        continue
                    if "متراژ" in k:
                        area_raw = v
                    elif "ساخت" in k:
                        construction_year_raw = v
                    elif "اتاق" in k:
                        bedrooms_raw = v

            elif wt == "UNEXPANDABLE_ROW":
                k = normalize_persian_text(str(data.get("title") or ""))
                v = str(data.get("value") or "").strip()
                if not v:
                    continue
                if "قیمت کل" in k or k == "قیمت":
                    price_raw = v
                elif "قیمت هر متر" in k:
                    price_per_sqm_raw = v
                elif "طبقه" in k:
                    floor_raw = v

            elif wt == "GROUP_FEATURE_ROW":
                for item in data.get("items", []):
                    title_f = normalize_persian_text(str(item.get("title") or ""))
                    avail = item.get("available")
                    if avail is None:
                        continue
                    avail_bool = bool(avail)
                    if "آسانسور" in title_f:
                        elevator = avail_bool
                    elif "پارکینگ" in title_f:
                        parking = avail_bool
                    elif "انباری" in title_f:
                        storage = avail_bool
                    elif "بالکن" in title_f:
                        balcony = avail_bool

            elif wt == "SELECTOR_ROW":
                modal_widgets = (
                    (data.get("action") or {})
                    .get("payload", {})
                    .get("modal_page", {})
                    .get("widget_list", [])
                )
                for mw in modal_widgets:
                    mwt = mw.get("widget_type") or mw.get("widgetType")
                    mdata = mw.get("data") or {}
                    if mwt == "FEATURE_ROW":
                        ftitle = normalize_persian_text(str(mdata.get("title") or ""))
                        # Feature presence inside modal indicates available unless stated otherwise
                        is_missing = "ندارد" in ftitle
                        if "آسانسور" in ftitle and elevator is None:
                            elevator = not is_missing
                        elif "پارکینگ" in ftitle and parking is None:
                            parking = not is_missing
                        elif "انباری" in ftitle and storage is None:
                            storage = not is_missing
                        elif "بالکن" in ftitle:
                            balcony = not is_missing
                    elif mwt == "UNEXPANDABLE_ROW":
                        mk = normalize_persian_text(str(mdata.get("title") or ""))
                        mv = str(mdata.get("value") or "").strip()
                        if mk and mv:
                            extra_attributes[mk] = mv

        # Enrich total floors from modal extra_attributes when floor_raw has no 'از'
        total_floors_extra = extra_attributes.get("تعداد کل طبقات ساختمان")
        if floor_raw and total_floors_extra and "از" not in floor_raw and "/" not in floor_raw:
            floor_raw = f"{floor_raw} از {total_floors_extra}"

        # JSON-LD / fallback ref enrichment if SSR widgets were partial
        if not area_raw and jsonld_apt:
            fs = (jsonld_apt.get("floorSize") or {}).get("value")
            if fs:
                area_raw = str(fs)
        if not bedrooms_raw and jsonld_apt and jsonld_apt.get("numberOfRooms"):
            bedrooms_raw = str(jsonld_apt["numberOfRooms"])

        # Map coordinates (respect fuzzy vs exact precision)
        latitude: Optional[float] = None
        longitude: Optional[float] = None
        geo_precision: Optional[str] = None
        geo_radius_m: Optional[int] = None
        for widget in sections.get("MAP", []):
            wt, data = self._widget_type_and_data(widget)
            if wt == "MAP_ROW":
                loc = data.get("location") or {}
                loc_type = str(loc.get("type") or "").upper()
                if loc_type == "FUZZY":
                    fuzzy = loc.get("fuzzy_data") or {}
                    pt = fuzzy.get("point") or {}
                    latitude = self._to_float(pt.get("latitude"))
                    longitude = self._to_float(pt.get("longitude"))
                    geo_precision = "fuzzy"
                    if fuzzy.get("radius") is not None:
                        geo_radius_m = int(fuzzy["radius"])
                elif loc_type == "EXACT":
                    pt = (loc.get("exact_data") or {}).get("point") or {}
                    latitude = self._to_float(pt.get("latitude"))
                    longitude = self._to_float(pt.get("longitude"))
                    geo_precision = "exact"
                    geo_radius_m = 0

        if (latitude is None or longitude is None) and jsonld_apt:
            geo = jsonld_apt.get("geo") or {}
            latitude = self._to_float(geo.get("latitude"))
            longitude = self._to_float(geo.get("longitude"))
            if latitude is not None and longitude is not None and geo_precision is None:
                geo_precision = "jsonld"

        price_numeric_hint = None
        if isinstance(webengage.get("price"), (int, float)) and webengage["price"] > 0:
            price_numeric_hint = int(webengage["price"])

        canonical_short_url = f"https://divar.ir/v/{listing_id}" if listing_id else source_url

        safe_raw_payload = {
            "token": listing_id,
            "canonical_url": source_url,
            "category_slug": webengage.get("category") or webengage.get("cat_3"),
            "district_slug": neighborhood_slug,
            "neighborhood_persian": neighborhood_raw,
            "webengage_price": webengage.get("price"),
            "extra_attributes": extra_attributes,
            "unavailable_after": seo.get("unavailableAfter"),
        }

        return RawListingRecord(
            listing_id=listing_id,
            source="divar",
            source_url=canonical_short_url,
            category=category,
            title=title,
            published_at_raw=published_at_raw,
            published_at=published_at,
            city=city,
            neighborhood_raw=neighborhood_raw,
            neighborhood_slug=neighborhood_slug,
            latitude=latitude,
            longitude=longitude,
            geo_precision=geo_precision,
            geo_radius_m=geo_radius_m,
            property_type="apartment",
            area_raw=area_raw,
            bedrooms_raw=bedrooms_raw,
            construction_year_raw=construction_year_raw,
            floor_raw=floor_raw,
            elevator=elevator,
            parking=parking,
            storage=storage,
            balcony=balcony,
            price_raw=price_raw,
            price_per_sqm_raw=price_per_sqm_raw,
            price_numeric_hint=price_numeric_hint,
            description=description,
            raw_payload=safe_raw_payload,
        )

    def _find_apartment_jsonld(self, html: str) -> Optional[dict[str, Any]]:
        for block in self.extract_jsonld_blocks(html):
            if isinstance(block, list):
                for item in block:
                    if isinstance(item, dict) and item.get("@type") == "Apartment":
                        return item
            elif isinstance(block, dict) and block.get("@type") == "Apartment":
                return block
        return None

    @staticmethod
    def _widget_type_and_data(widget: Any) -> tuple[str, dict[str, Any]]:
        if not isinstance(widget, dict):
            return "", {}
        dto = widget.get("dto")
        if isinstance(dto, dict):
            wt = str(widget.get("widgetType") or dto.get("widget_type") or "")
            data = dto.get("data") or {}
            return wt, data if isinstance(data, dict) else {}
        wt = str(widget.get("widgetType") or widget.get("widget_type") or "")
        data = widget.get("data") or {}
        return wt, data if isinstance(data, dict) else {}

    @staticmethod
    def _to_float(val: Any) -> Optional[float]:
        if val is None or val == "":
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None
