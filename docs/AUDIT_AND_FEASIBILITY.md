# Divar Real Estate Data Collector — Audit & Feasibility Report

**Audit Date:** 2026-11-27  
**Scope:** Tehran Residential Apartment Sales (`buy-apartment`)  
**Target Platform:** `https://divar.ir`

---

## 1. Environment Audit

- **Operating System:** Microsoft Windows
- **Python Runtime:** Python 3.15.2 (`pip 26.2.2`), isolated in `.venv/`
- **Docker:** Docker Engine 29.9.3 + Docker Compose v5.7.0 installed (Docker Desktop daemon stopped at initial audit time)
- **PostgreSQL:** Local system service not pre-installed; PostgreSQL 16 provided via `docker-compose.yml` (`postgres:16-alpine`), with `psycopg[binary]` + `asyncpg` drivers verified as Python 3.15 binary wheels.
- **Core Stack Verified (`cp315-win_amd64` / `py3-none-any` wheels):** `fastapi==0.165.0`, `uvicorn==0.54.0`, `sqlalchemy==2.1.9`, `alembic==1.20.1`, `pydantic==2.14.4`, `pydantic-settings==2.16.3`, `httpx==0.29.0`, `beautifulsoup4==4.15.0`, `lxml==6.1.3`, `flet==1.1.4`, `flet-desktop==1.1.4`, `flet-charts==1.1.4`, `pyarrow==26.0.1`, `pandas==3.1.1`, `structlog==26.1.0`.

---

## 2. Permitted Access & Compliance Audit

### 2.1 `robots.txt` Verification (`https://divar.ir/robots.txt`)
Observed HTTP `200 OK` (`Content-Type: text/plain`):

```text
User-agent: *
Disallow: /my-divar/*
Disallow: /new
Disallow: /s/*/*?*q=*
Disallow: /adminbot
```

**Implications Enforced in Code:**
- All requests to `/my-divar/*`, `/new`, `/adminbot`, and any search URL containing `q=` query parameters are **strictly blocked** by `RobotsComplianceChecker`.
- Listing pages (`/s/tehran/buy-apartment`, `?page=1`, `?page=2`) and detail pages (`/v/<token>`) are not disallowed in `robots.txt` and return `<meta name="robots" content="INDEX,FOLLOW">`.

### 2.2 Terms of Service & Official Developer Platform (Kenar Divar)
- **Terms of Service:** Divar's Terms of Service prohibit automated bots, aggressive bulk scraping, and unauthorized harvesting of user contact details (seller phone numbers, personal names).
- **Official API (`https://divar.ir/kenar`):** Divar offers the **Kenar Divar Open Platform API** (`divar-ir` SDKs) using OAuth and registered `x-api-key` credentials for authorized post/user add-ons, inspection reports, and chat integrations. Kenar does **not** expose an anonymous bulk marketplace feed without developer registration and post-level authorization.
- **Compliance Posture of This Application:**
  1. Never bypass CAPTCHA, authentication, or WAF/anti-bot controls.
  2. Never rotate proxies or spoof identity to evade rate limits.
  3. Never request or extract seller phone numbers (`contact` endpoints); automatically redact any phone numbers incidentally written in listing descriptions.
  4. Enforce a hard minimum request delay of `>= 2.5` seconds (default `3.5` seconds) and conservative page/record limits.
  5. Immediately stop a collection job (`status="stopped_restricted"`) on HTTP `401`, `403`, `429`, CAPTCHA indicators, or `hasSSRUnauthorizedError=True`.

---

## 3. Verified Public Endpoints & Metadata Structures

All endpoints below were empirically verified via polite read-only HTTP GET requests on 2026-11-27:

### 3.1 Public SSR Browse Page (`https://divar.ir/s/tehran/buy-apartment`)
- Returns HTTP `200 OK` HTML served via `Sotoon CDN`.
- Contains:
  - **JSON-LD (`<script type="application/ld+json">`):**
    - Block 0: `schema.org/BreadcrumbList`
    - Block 1: `schema.org/WebSite`
    - Block 2: Array of ~24 `schema.org/Apartment` objects containing `url`, `name`, `numberOfRooms`, `floorSize.value` (`unitCode: "MTK"`), `web_info.{title, city_persian, district_persian, category_slug_persian}`, and `geo.{latitude, longitude, address}`.
  - **SSR State (`window.__PRELOADED_STATE__.nb`):**
    - `listWidgets`: list of widget DTOs and `actionLog.server_side_info.info.tokens` (~24 listing tokens per page).
    - `pagination`: `hasMore`, `data.page`, `data.last_post_date`, `data.search_uid`.
    - `seoDetails`: `canonical`, `robotsMetaData` (`index: True, follow: True`).
    - `hasSSRUnauthorizedError`: boolean restriction indicator.

### 3.2 Public SSR Detail Page (`https://divar.ir/v/<token>`)
- Canonicalizes/redirects via UTF-8 percent-encoded Persian slug URL and returns HTTP `200 OK` HTML.
- Contains **JSON-LD** (`BreadcrumbList` + `Apartment`) and **`window.__PRELOADED_STATE__.currentPost.post`**:
  - `token`: canonical `listing_id` (e.g., `"gawDXj5n"`).
  - `city`: `{"id": "1", "slug": "tehran", "name": "تهران"}`.
  - `webengage`: `cat_1` (`"real-estate"`), `cat_2` (`"residential-sell"`), `cat_3` (`"apartment-sell"`), `district` (neighborhood slug, e.g., `"rah-ahan-tehran"`), `price`, `city`, `category`.
  - `seo.webInfo`: `title`, `district_persian`, `city_persian`, `category_slug_persian`, `unavailableAfter`.
  - `sections.TITLE`: `LEGEND_TITLE_ROW` (`title`), `EXPANDABLE_SECTION` (`widget_list[0].data.text` containing `"انتشار آگهی: ۱۷ آبان ۱۴۰۵، ۱۶:۲۳"` Jalali timestamp).
  - `sections.LIST_DATA`:
    - `GROUP_INFO_ROW`: `متراژ` (area), `ساخت` (construction year), `اتاق` (bedrooms).
    - `UNEXPANDABLE_ROW`: `قیمت کل`, `قیمت هر متر`, `طبقه` (e.g., `"۳"` or `"۳ از ۵"`).
    - `GROUP_FEATURE_ROW`: `آسانسور`, `پارکینگ`, `انباری` with boolean `available`.
    - `SELECTOR_ROW` (`"سایر ویژگی‌ها و امکانات"`) -> `modal_page.widget_list`: contains `UNEXPANDABLE_ROW` and `FEATURE_ROW` items including `بالکن` (balcony) and deed/document notes when provided.
  - `sections.DESCRIPTION`: `DESCRIPTION_ROW.text`.
  - `sections.MAP`: `MAP_ROW.location` — `type="FUZZY"` (`fuzzy_data.point.{latitude, longitude}`, `radius=500`) or `type="EXACT"` (`exact_data.point.{latitude, longitude}`).

### 3.3 Public Geographic Reference (`https://map.divarcdn.com/places-web.json`)
- Referenced directly inside `window.env.MULTICITY_DATA_URL` on Divar pages.
- Returns JSON array of `4,292` Iranian locations, including `453` Tehran neighborhood entries (`parent == 1`, `type == "4"`) with `id`, `name`, `slug`, and optional `second_slug`.

---

## 4. Field Availability Matrix

| Field | Availability | Source Location | Notes / Caveats |
|---|---|---|---|
| `listing_id` (`token`) | Reliable | `post.token` / URL | 8-char alphanumeric token |
| `source_url` | Reliable | Canonical URL / JSON-LD | UTF-8 percent-encoded when fetched |
| `published_at` | Reliable | `sections.TITLE` `EXPANDABLE_SECTION` | Jalali text converted cleanly to UTC |
| `city`, `neighborhood` | Reliable | `seo.webInfo.district_persian` & `webengage.district` | Note: Divar calls neighborhood "district" |
| `district` (Tehran 1–22) | Mapped / Nullable | Curated Tehran lookup table | Left `NULL` if unmapped; never guessed |
| `geographic_coordinates` | Conditional | `sections.MAP` / JSON-LD `geo` | Often fuzzy (~500m radius); precision stored |
| `area_sqm`, `bedrooms`, `construction_year` | Reliable | `GROUP_INFO_ROW` | Nullable; `"قبل از ۱۳۷۰"` not fabricated as exact year |
| `floor_number`, `total_floors` | Partial | `UNEXPANDABLE_ROW` (`طبقه`) | `total_floors` only present when `"X از Y"` format used |
| `elevator`, `parking`, `storage` | Reliable | `GROUP_FEATURE_ROW` | Boolean `available` |
| `balcony` | Partial | `SELECTOR_ROW` modal `FEATURE_ROW` | Present only when seller specifies extra features |
| `price_raw`, `price_amount`, `price_per_sqm` | Reliable (when non-negotiable) | `UNEXPANDABLE_ROW` (`قیمت کل` / `قیمت هر متر`) | May be `"توافقی"` (negotiable -> `price_amount=NULL`) |
| `description` | Reliable | `sections.DESCRIPTION` | PII/phone numbers automatically redacted |
| Seller phone / personal name | **Prohibited** | N/A | Intentionally not collected |

---

## 5. Documented Technical Limitations

1. **Intermittent Empty SSR Shells:** Live verification showed that Sotoon CDN / Node SSR can return HTTP `200 OK` with an empty client-side SPA shell (`nb.listWidgets == []`, `nb.seoDetails.title is None`) on deeper pages (`?page=2+`) or filtered neighborhood subpaths (`/s/tehran/buy-apartment/<slug>`). The crawler explicitly detects `EmptySSRShellError` and stops gracefully instead of retrying aggressively or attempting anti-bot evasion.
2. **Playwright Not Enabled by Default:** Because Divar SSR HTML already provides full structured `__PRELOADED_STATE__` and JSON-LD when permitted, and running headless browser loops against anti-bot JS challenges would conflict with compliance restrictions, the primary live adapter uses polite `httpx` SSR HTML requests. An offline `divar_fixture` adapter replays sanitized Divar SSR HTML fixtures through the exact same parser and pipeline for deterministic testing and CI.
3. **Neighborhood vs. Municipal District:** Divar exposes neighborhood names (`نیروی هوایی`, `پونک`, `سعادت‌آباد`) under `district_persian` rather than Tehran's 22 municipal regions (`منطقه ۱`–`منطقه ۲۲`). A curated reference mapping resolves verified Tehran municipal districts and keeps unmapped neighborhoods `NULL` with `incomplete_location` flagging if needed.
