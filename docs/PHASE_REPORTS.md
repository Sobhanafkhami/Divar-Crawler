# Development Phase Reports

---

## Phase 1: Audit and Research

### 1. What Was Implemented
- Audited the local Windows environment (Python 3.15.2, pip 26.2.2, Docker Desktop 29.9.3 / Compose v5.7.0, Git repository on `main`).
- Created an isolated Python 3.15 virtual environment (`.venv`) and verified binary wheel installation for all backend, crawler, export, testing, and Flet desktop dependencies.
- Conducted a polite, read-only technical and compliance audit of `divar.ir` (`robots.txt`, Terms of Service, Kenar Divar Open Platform, `divar.ir/s/tehran/buy-apartment`, `divar.ir/v/<token>`, and `map.divarcdn.com/places-web.json`).
- Documented the complete feasibility findings, decoupled architecture, ML target leakage prevention & outlier treatment policy, environment template, and reproducible audit script.

### 2. Files Created or Modified
- `.gitignore`
- `.env.example`
- `requirements.txt`
- `pyproject.toml`
- `docs/AUDIT_AND_FEASIBILITY.md`
- `docs/ARCHITECTURE.md`
- `docs/OUTLIER_AND_ML_POLICY.md`
- `docs/PHASE_REPORTS.md`
- `scripts/audit_divar.py`

### 3. Tests Performed
- Dependency integrity check via `.venv\Scripts\python.exe -m pip check`.
- Read-only `robots.txt` compliance check via `.venv\Scripts\python.exe scripts/audit_divar.py --robots-only`.
- Live read-only SSR metadata inspection across `divar.ir/robots.txt`, `divar.ir/s/tehran/buy-apartment`, `divar.ir/v/gawDXj5n`, and `map.divarcdn.com/places-web.json`.

### 4. Actual Results
- `pip check` reported zero dependency conflicts across all installed packages.
- `divar.ir/robots.txt` returned HTTP 200 disallowing `/my-divar/*`, `/new`, `/s/*/*?*q=*`, and `/adminbot`, while permitting public listing browse (`/s/tehran/buy-apartment`) and detail pages (`/v/<token>`).
- Verified rich structured data in SSR HTML (`schema.org/Apartment` JSON-LD + `window.__PRELOADED_STATE__.currentPost.post` + `places-web.json` with 453 Tehran neighborhoods).

### 5. Known Limitations
- Divar's Terms of Service prohibit automated bulk scraping and contact data harvesting; Kenar Divar API requires developer registration and OAuth scopes.
- Deep pagination (`?page=2+`) and some neighborhood URLs intermittently return an empty SSR SPA shell (`nb.listWidgets == []`) from Sotoon CDN; the crawler will detect and stop gracefully without attempting anti-bot evasion.
- Divar's `district_persian` corresponds to Tehran neighborhoods rather than Tehran's 22 municipal districts (`منطقه ۱`–`منطقه ۲۲`); municipal district mapping requires a curated reference lookup table and leaves unmapped records `NULL`.
- Docker Desktop daemon is currently stopped locally; Docker PostgreSQL verification is deferred to Phase 2/Phase 7 startup.

### 6. Remaining Tasks
- Phase 2: Backend foundation, SQLAlchemy ORM models, Alembic migrations, and Tehran neighborhood seeding.
- Phase 3: Modular crawler engine, compliance guardrails, and Divar SSR/fixture adapters.
- Phase 4: Normalization pipeline, deduplication, historical snapshots, and FastAPI REST endpoints.
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.



---

## Phase 4: Data Pipeline, Historical Snapshots, and REST API

### 1. What Was Implemented
- Implemented the 10-stage normalization and validation pipeline (`backend/app/crawler/pipelines/`): Persian/Arabic character normalization, Persian/Arabic numeral conversion, room-word parsing, PII phone-number redaction (`sanitizer.py`), strict Toman/Rial currency conversion without silent unit guessing (`price.py`), area/year/floor parsing (`area.py`), Tehran neighborhood & 22-district resolution (`location.py`), SHA-256 content-fingerprint deduplication (`dedup.py`), domain-bound + batch IQR outlier evaluation (`quality.py`), and `ListingProcessor` (`processor.py`).
- Implemented repository layer (`listing_repo.py`, `snapshot_repo.py`, `job_repo.py`, `neighborhood_repo.py`, `quality_repo.py`) with transaction-safe upserts and append-only `listing_snapshots` tracking `price_changed`, `price_delta`, `attributes_changed`, and `changed_fields`.
- Implemented non-blocking background job manager (`CrawlerWorkerManager`), `CrawlerService`, `ListingService`, `StatisticsService`, and `QualityService`.
- Built and mounted FastAPI v1 REST routes (`/api/v1/crawler/{start,pause,resume,stop,status,jobs,jobs/{job_id}}`, `/api/v1/listings`, `/api/v1/listings/{listing_id}`, `/api/v1/statistics`, `/api/v1/data-quality`, `/api/v1/neighborhoods`) with Pydantic validation and optional `X-API-Key` protection.
- Added unit tests for price parsing, area/floor/location/PII sanitization, deduplication, and quality/outliers, plus async integration tests for snapshot history, crawler lifecycle (pause/resume/stop), and FastAPI endpoints.

### 2. Files Created or Modified
- `backend/app/crawler/pipelines/{__init__.py,persian.py,sanitizer.py,price.py,area.py,location.py,dedup.py,quality.py,processor.py}`
- `backend/app/crawler/engine.py` (added `should_fetch_ref` district/neighborhood pre-filter hook)
- `backend/app/crawler/scheduler/{__init__.py,worker.py}`
- `backend/app/repositories/{__init__.py,listing_repo.py,snapshot_repo.py,job_repo.py,neighborhood_repo.py,quality_repo.py}`
- `backend/app/services/{__init__.py,crawler_service.py,listing_service.py,statistics_service.py,quality_service.py}`
- `backend/app/schemas/{__init__.py,common.py,crawler.py,listing.py,statistics.py,quality.py,neighborhood.py}`
- `backend/app/api/{__init__.py,deps.py,v1/__init__.py,v1/crawler.py,v1/listings.py,v1/statistics.py,v1/quality.py,v1/neighborhoods.py,v1/router.py}`
- `backend/app/main.py`
- `tests/conftest.py`
- `tests/unit/{test_price_parsing.py,test_area_and_location.py,test_quality_and_outliers.py,test_deduplication.py}`
- `tests/integration/{test_database_and_snapshots.py,test_crawler_lifecycle.py,test_api_endpoints.py}`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed full unit + integration test suite via `.venv\Scripts\pytest.exe tests/ -v`.

### 4. Actual Results
- All `32` automated unit and integration tests passed (`32 passed in 3.91s`) with zero warnings.
- Verified: Rial-to-Toman ÷10 conversion, non-conversion of ambiguous-currency prices (`price_amount=None`), PII phone redaction, historical snapshot price & bedroom diff tracking across v1/v2 runs, near-duplicate flagging, pause/resume/stop background job lifecycle, and REST API compliance rejections (`HTTP 422`).

### 5. Known Limitations
- Dataset export endpoints (`GET /api/v1/export` and `/api/v1/export/preview`) and Flet desktop screens are implemented in Phases 5 and 6.
- Batch IQR outlier detection activates automatically once `>= 8` non-duplicate priced records are present.

### 6. Remaining Tasks
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.




---

## Phase 3: Crawler Engine

### 1. What Was Implemented
- Implemented pure-Python Jalali date conversion and Divar publish timestamp parser (`backend/app/utils/jalali.py`).
- Built modular crawler abstractions (`CrawlConfig`, `DiscoveredListingRef`, `PageFetchResult`, `RawListingRecord`, `SourceAdapter`, `CrawlRunStats`) and compliance exceptions (`AccessRestrictedError`, `RobotsDisallowedError`, `EmptySSRShellError`, `TransientFetchError`).
- Implemented strict compliance policy enforcement (`backend/app/crawler/policy.py`): `RobotsComplianceChecker`, UTF-8 URL path encoder, hard minimum request delay (`>= 2.5s`), category/adapter whitelist, and automatic restriction detection (HTTP 401/403/429, CAPTCHA/Turnstile markers, `hasSSRUnauthorizedError`).
- Implemented `DivarParser` (`backend/app/crawler/parsers/divar_parser.py`) supporting browse discovery and detail extraction from JSON-LD, `window.__PRELOADED_STATE__` (including modal extra features like balcony and map fuzzy/exact location), and BeautifulSoup fallback without touching private contact endpoints.
- Implemented `DivarPublicSSRAdapter`, deterministic `DivarFixtureAdapter`, `AdapterRegistry`, and cooperative async `CrawlerEngine` (pause/resume/stop, incremental seen-ID stop threshold, structured logging).
- Generated sanitized Divar SSR HTML fixtures (`12` v1 listings + `2` v2 snapshot update fixtures) and wrote Phase 3 unit tests.

### 2. Files Created or Modified
- `backend/app/core/exceptions.py`
- `backend/app/utils/jalali.py`
- `backend/app/crawler/{__init__.py,base.py,policy.py,registry.py,engine.py}`
- `backend/app/crawler/parsers/{__init__.py,divar_parser.py}`
- `backend/app/crawler/adapters/{__init__.py,divar_ssr.py,divar_fixture.py}`
- `scripts/generate_test_fixtures.py`
- `tests/fixtures/divar_ssr/...`, `tests/fixtures/divar_ssr_v2/...`
- `tests/unit/{test_persian_and_jalali.py,test_policy_and_robots.py,test_divar_parser.py}`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Generated deterministic SSR fixtures via `scripts/generate_test_fixtures.py`.
- Executed `pytest tests/unit/test_persian_and_jalali.py tests/unit/test_policy_and_robots.py tests/unit/test_divar_parser.py -v`.
- Executed a single polite live parse smoke verification via `DivarPublicSSRAdapter` (`limit=1, max_pages=1, request_delay_sec=3.5`).

### 4. Actual Results
- All `11` Phase 3 unit tests passed (`11 passed in 0.98s`).
- Live polite smoke test fetched `https://divar.ir/s/tehran/buy-apartment` (`24` listing refs discovered) and parsed detail page `waFcj2Ey` (`مجیدیه`, `30` sqm, `1` bedroom, `1392`, `6,800,000,000 تومان`, `226,666,000 تومان/متر`, `geo_precision="exact"`, `published_at="2026-11-24T07:08:00+00:00"`).

### 5. Known Limitations
- As verified in Phase 1, deep browse pages (`?page=2+`) or certain neighborhood sub-URLs may return an empty SSR shell; `CrawlerEngine` intentionally treats `is_empty_ssr_shell=True` as a safe stopping point.
- District/neighborhood pre-filtering hook and full 10-stage normalization/snapshot persistence are implemented in Phase 4.

### 6. Remaining Tasks
- Phase 4: Normalization pipeline, deduplication, historical snapshots, and FastAPI REST endpoints.
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.



---

## Phase 4: Data Pipeline, Historical Snapshots, and REST API

### 1. What Was Implemented
- Implemented the 10-stage normalization and validation pipeline (`backend/app/crawler/pipelines/`): Persian/Arabic character normalization, Persian/Arabic numeral conversion, room-word parsing, PII phone-number redaction (`sanitizer.py`), strict Toman/Rial currency conversion without silent unit guessing (`price.py`), area/year/floor parsing (`area.py`), Tehran neighborhood & 22-district resolution (`location.py`), SHA-256 content-fingerprint deduplication (`dedup.py`), domain-bound + batch IQR outlier evaluation (`quality.py`), and `ListingProcessor` (`processor.py`).
- Implemented repository layer (`listing_repo.py`, `snapshot_repo.py`, `job_repo.py`, `neighborhood_repo.py`, `quality_repo.py`) with transaction-safe upserts and append-only `listing_snapshots` tracking `price_changed`, `price_delta`, `attributes_changed`, and `changed_fields`.
- Implemented non-blocking background job manager (`CrawlerWorkerManager`), `CrawlerService`, `ListingService`, `StatisticsService`, and `QualityService`.
- Built and mounted FastAPI v1 REST routes (`/api/v1/crawler/{start,pause,resume,stop,status,jobs,jobs/{job_id}}`, `/api/v1/listings`, `/api/v1/listings/{listing_id}`, `/api/v1/statistics`, `/api/v1/data-quality`, `/api/v1/neighborhoods`) with Pydantic validation and optional `X-API-Key` protection.
- Added unit tests for price parsing, area/floor/location/PII sanitization, deduplication, and quality/outliers, plus async integration tests for snapshot history, crawler lifecycle (pause/resume/stop), and FastAPI endpoints.

### 2. Files Created or Modified
- `backend/app/crawler/pipelines/{__init__.py,persian.py,sanitizer.py,price.py,area.py,location.py,dedup.py,quality.py,processor.py}`
- `backend/app/crawler/engine.py` (added `should_fetch_ref` district/neighborhood pre-filter hook)
- `backend/app/crawler/scheduler/{__init__.py,worker.py}`
- `backend/app/repositories/{__init__.py,listing_repo.py,snapshot_repo.py,job_repo.py,neighborhood_repo.py,quality_repo.py}`
- `backend/app/services/{__init__.py,crawler_service.py,listing_service.py,statistics_service.py,quality_service.py}`
- `backend/app/schemas/{__init__.py,common.py,crawler.py,listing.py,statistics.py,quality.py,neighborhood.py}`
- `backend/app/api/{__init__.py,deps.py,v1/__init__.py,v1/crawler.py,v1/listings.py,v1/statistics.py,v1/quality.py,v1/neighborhoods.py,v1/router.py}`
- `backend/app/main.py`
- `tests/conftest.py`
- `tests/unit/{test_price_parsing.py,test_area_and_location.py,test_quality_and_outliers.py,test_deduplication.py}`
- `tests/integration/{test_database_and_snapshots.py,test_crawler_lifecycle.py,test_api_endpoints.py}`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed full unit + integration test suite via `.venv\Scripts\pytest.exe tests/ -v`.

### 4. Actual Results
- All `32` automated unit and integration tests passed (`32 passed in 3.91s`) with zero warnings.
- Verified: Rial-to-Toman ÷10 conversion, non-conversion of ambiguous-currency prices (`price_amount=None`), PII phone redaction, historical snapshot price & bedroom diff tracking across v1/v2 runs, near-duplicate flagging, pause/resume/stop background job lifecycle, and REST API compliance rejections (`HTTP 422`).

### 5. Known Limitations
- Dataset export endpoints (`GET /api/v1/export` and `/api/v1/export/preview`) and Flet desktop screens are implemented in Phases 5 and 6.
- Batch IQR outlier detection activates automatically once `>= 8` non-duplicate priced records are present.

### 6. Remaining Tasks
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.





---

## Phase 2: Backend Foundation

### 1. What Was Implemented
- Implemented `Settings` configuration (`backend/app/core/config.py`) loading PostgreSQL, API, compliance delay floors (`>= 2.5s`), and data quality thresholds from `.env`.
- Implemented structured logging (`structlog`), optional `X-API-Key` security (`secrets.compare_digest`), and standardized FastAPI exception handlers.
- Designed and implemented all 7 PostgreSQL ORM models (`sources`, `neighborhoods`, `listings`, `listing_snapshots`, `collection_jobs`, `collection_logs`, `data_quality_reports`) with `UniqueConstraint("source", "listing_id")`, `BIGINT` pricing columns, composite indexes, and SQLite-compatible PK variants for unit/integration testing.
- Created Alembic environment (`alembic.ini`, `migrations/env.py`) and initial migration (`0001_initial_schema`).
- Built Persian text/digit normalization utility (`backend/app/utils/persian_text.py`), curated Tehran 22-district neighborhood reference map, idempotent seed service (`seed.py`), CLI script (`scripts/seed_neighborhoods.py`), Docker Compose `db` service (`postgres:16-alpine` on host port `5433` to avoid colliding with pre-existing local Postgres on `5432`), and FastAPI `/health` entrypoint.

### 2. Files Created or Modified
- `backend/__init__.py`, `backend/app/__init__.py`, `backend/app/main.py`
- `backend/app/core/{__init__.py,config.py,logging.py,security.py,exceptions.py}`
- `backend/app/database/{__init__.py,base.py,session.py,tehran_neighborhoods.py,seed.py}`
- `backend/app/models/{__init__.py,source.py,neighborhood.py,listing.py,listing_snapshot.py,collection_job.py,collection_log.py,data_quality_report.py}`
- `backend/app/utils/{__init__.py,persian_text.py}`
- `alembic.ini`, `migrations/{env.py,script.py.mako,versions/0001_initial_schema.py}`
- `scripts/seed_neighborhoods.py`, `docker-compose.yml`, `.env.example`, `requirements.txt`, `pyproject.toml`

### 3. Tests Performed
- Started PostgreSQL 16 via `docker compose up -d db` and waited for healthcheck.
- Ran `alembic upgrade head` against PostgreSQL 16.
- Ran `scripts/seed_neighborhoods.py --sync-divar` to seed `sources` and Tehran `neighborhoods`.
- Verified FastAPI `/health` endpoint via `TestClient(app)` against live PostgreSQL 16.
- Inspected PostgreSQL tables and row counts via `psql`.

### 4. Actual Results
- Notice: Host port `5432` was already allocated by an existing user container (`postgres_db`); Compose PostgreSQL 16 service was bound to host port `5433` cleanly.
- Discovered and resolved missing `greenlet` dependency required by `sqlalchemy[asyncio]` (installed `greenlet-3.5.6` binary wheel and pinned in `requirements.txt`).
- `alembic upgrade head` succeeded cleanly, creating all 7 application tables + `alembic_version`.
- `seed_neighborhoods.py --sync-divar` inserted `sources=1` (`divar`) and `neighborhoods=525` (`232` mapped to municipal districts 1–22; remaining left `NULL`).
- `/health` returned HTTP `200` with `{"status": "ok", "database": "connected", "version": "0.1.0"}`.

### 5. Known Limitations
- Only `health` route is exposed so far; REST API endpoints for crawler, listings, statistics, quality, and export will be implemented in Phases 4 and 6.
- 293 niche/sub-neighborhood entries imported from `places-web.json` do not yet have municipal district numbers mapped and intentionally remain `NULL` rather than guessed.

### 6. Remaining Tasks
- Phase 3: Modular crawler engine, compliance guardrails, and Divar SSR/fixture adapters.
- Phase 4: Normalization pipeline, deduplication, historical snapshots, and FastAPI REST endpoints.
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.



---

## Phase 4: Data Pipeline, Historical Snapshots, and REST API

### 1. What Was Implemented
- Implemented the 10-stage normalization and validation pipeline (`backend/app/crawler/pipelines/`): Persian/Arabic character normalization, Persian/Arabic numeral conversion, room-word parsing, PII phone-number redaction (`sanitizer.py`), strict Toman/Rial currency conversion without silent unit guessing (`price.py`), area/year/floor parsing (`area.py`), Tehran neighborhood & 22-district resolution (`location.py`), SHA-256 content-fingerprint deduplication (`dedup.py`), domain-bound + batch IQR outlier evaluation (`quality.py`), and `ListingProcessor` (`processor.py`).
- Implemented repository layer (`listing_repo.py`, `snapshot_repo.py`, `job_repo.py`, `neighborhood_repo.py`, `quality_repo.py`) with transaction-safe upserts and append-only `listing_snapshots` tracking `price_changed`, `price_delta`, `attributes_changed`, and `changed_fields`.
- Implemented non-blocking background job manager (`CrawlerWorkerManager`), `CrawlerService`, `ListingService`, `StatisticsService`, and `QualityService`.
- Built and mounted FastAPI v1 REST routes (`/api/v1/crawler/{start,pause,resume,stop,status,jobs,jobs/{job_id}}`, `/api/v1/listings`, `/api/v1/listings/{listing_id}`, `/api/v1/statistics`, `/api/v1/data-quality`, `/api/v1/neighborhoods`) with Pydantic validation and optional `X-API-Key` protection.
- Added unit tests for price parsing, area/floor/location/PII sanitization, deduplication, and quality/outliers, plus async integration tests for snapshot history, crawler lifecycle (pause/resume/stop), and FastAPI endpoints.

### 2. Files Created or Modified
- `backend/app/crawler/pipelines/{__init__.py,persian.py,sanitizer.py,price.py,area.py,location.py,dedup.py,quality.py,processor.py}`
- `backend/app/crawler/engine.py` (added `should_fetch_ref` district/neighborhood pre-filter hook)
- `backend/app/crawler/scheduler/{__init__.py,worker.py}`
- `backend/app/repositories/{__init__.py,listing_repo.py,snapshot_repo.py,job_repo.py,neighborhood_repo.py,quality_repo.py}`
- `backend/app/services/{__init__.py,crawler_service.py,listing_service.py,statistics_service.py,quality_service.py}`
- `backend/app/schemas/{__init__.py,common.py,crawler.py,listing.py,statistics.py,quality.py,neighborhood.py}`
- `backend/app/api/{__init__.py,deps.py,v1/__init__.py,v1/crawler.py,v1/listings.py,v1/statistics.py,v1/quality.py,v1/neighborhoods.py,v1/router.py}`
- `backend/app/main.py`
- `tests/conftest.py`
- `tests/unit/{test_price_parsing.py,test_area_and_location.py,test_quality_and_outliers.py,test_deduplication.py}`
- `tests/integration/{test_database_and_snapshots.py,test_crawler_lifecycle.py,test_api_endpoints.py}`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed full unit + integration test suite via `.venv\Scripts\pytest.exe tests/ -v`.

### 4. Actual Results
- All `32` automated unit and integration tests passed (`32 passed in 3.91s`) with zero warnings.
- Verified: Rial-to-Toman ÷10 conversion, non-conversion of ambiguous-currency prices (`price_amount=None`), PII phone redaction, historical snapshot price & bedroom diff tracking across v1/v2 runs, near-duplicate flagging, pause/resume/stop background job lifecycle, and REST API compliance rejections (`HTTP 422`).

### 5. Known Limitations
- Dataset export endpoints (`GET /api/v1/export` and `/api/v1/export/preview`) and Flet desktop screens are implemented in Phases 5 and 6.
- Batch IQR outlier detection activates automatically once `>= 8` non-duplicate priced records are present.

### 6. Remaining Tasks
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.




---

## Phase 3: Crawler Engine

### 1. What Was Implemented
- Implemented pure-Python Jalali date conversion and Divar publish timestamp parser (`backend/app/utils/jalali.py`).
- Built modular crawler abstractions (`CrawlConfig`, `DiscoveredListingRef`, `PageFetchResult`, `RawListingRecord`, `SourceAdapter`, `CrawlRunStats`) and compliance exceptions (`AccessRestrictedError`, `RobotsDisallowedError`, `EmptySSRShellError`, `TransientFetchError`).
- Implemented strict compliance policy enforcement (`backend/app/crawler/policy.py`): `RobotsComplianceChecker`, UTF-8 URL path encoder, hard minimum request delay (`>= 2.5s`), category/adapter whitelist, and automatic restriction detection (HTTP 401/403/429, CAPTCHA/Turnstile markers, `hasSSRUnauthorizedError`).
- Implemented `DivarParser` (`backend/app/crawler/parsers/divar_parser.py`) supporting browse discovery and detail extraction from JSON-LD, `window.__PRELOADED_STATE__` (including modal extra features like balcony and map fuzzy/exact location), and BeautifulSoup fallback without touching private contact endpoints.
- Implemented `DivarPublicSSRAdapter`, deterministic `DivarFixtureAdapter`, `AdapterRegistry`, and cooperative async `CrawlerEngine` (pause/resume/stop, incremental seen-ID stop threshold, structured logging).
- Generated sanitized Divar SSR HTML fixtures (`12` v1 listings + `2` v2 snapshot update fixtures) and wrote Phase 3 unit tests.

### 2. Files Created or Modified
- `backend/app/core/exceptions.py`
- `backend/app/utils/jalali.py`
- `backend/app/crawler/{__init__.py,base.py,policy.py,registry.py,engine.py}`
- `backend/app/crawler/parsers/{__init__.py,divar_parser.py}`
- `backend/app/crawler/adapters/{__init__.py,divar_ssr.py,divar_fixture.py}`
- `scripts/generate_test_fixtures.py`
- `tests/fixtures/divar_ssr/...`, `tests/fixtures/divar_ssr_v2/...`
- `tests/unit/{test_persian_and_jalali.py,test_policy_and_robots.py,test_divar_parser.py}`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Generated deterministic SSR fixtures via `scripts/generate_test_fixtures.py`.
- Executed `pytest tests/unit/test_persian_and_jalali.py tests/unit/test_policy_and_robots.py tests/unit/test_divar_parser.py -v`.
- Executed a single polite live parse smoke verification via `DivarPublicSSRAdapter` (`limit=1, max_pages=1, request_delay_sec=3.5`).

### 4. Actual Results
- All `11` Phase 3 unit tests passed (`11 passed in 0.98s`).
- Live polite smoke test fetched `https://divar.ir/s/tehran/buy-apartment` (`24` listing refs discovered) and parsed detail page `waFcj2Ey` (`مجیدیه`, `30` sqm, `1` bedroom, `1392`, `6,800,000,000 تومان`, `226,666,000 تومان/متر`, `geo_precision="exact"`, `published_at="2026-11-24T07:08:00+00:00"`).

### 5. Known Limitations
- As verified in Phase 1, deep browse pages (`?page=2+`) or certain neighborhood sub-URLs may return an empty SSR shell; `CrawlerEngine` intentionally treats `is_empty_ssr_shell=True` as a safe stopping point.
- District/neighborhood pre-filtering hook and full 10-stage normalization/snapshot persistence are implemented in Phase 4.

### 6. Remaining Tasks
- Phase 4: Normalization pipeline, deduplication, historical snapshots, and FastAPI REST endpoints.
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.



---

## Phase 4: Data Pipeline, Historical Snapshots, and REST API

### 1. What Was Implemented
- Implemented the 10-stage normalization and validation pipeline (`backend/app/crawler/pipelines/`): Persian/Arabic character normalization, Persian/Arabic numeral conversion, room-word parsing, PII phone-number redaction (`sanitizer.py`), strict Toman/Rial currency conversion without silent unit guessing (`price.py`), area/year/floor parsing (`area.py`), Tehran neighborhood & 22-district resolution (`location.py`), SHA-256 content-fingerprint deduplication (`dedup.py`), domain-bound + batch IQR outlier evaluation (`quality.py`), and `ListingProcessor` (`processor.py`).
- Implemented repository layer (`listing_repo.py`, `snapshot_repo.py`, `job_repo.py`, `neighborhood_repo.py`, `quality_repo.py`) with transaction-safe upserts and append-only `listing_snapshots` tracking `price_changed`, `price_delta`, `attributes_changed`, and `changed_fields`.
- Implemented non-blocking background job manager (`CrawlerWorkerManager`), `CrawlerService`, `ListingService`, `StatisticsService`, and `QualityService`.
- Built and mounted FastAPI v1 REST routes (`/api/v1/crawler/{start,pause,resume,stop,status,jobs,jobs/{job_id}}`, `/api/v1/listings`, `/api/v1/listings/{listing_id}`, `/api/v1/statistics`, `/api/v1/data-quality`, `/api/v1/neighborhoods`) with Pydantic validation and optional `X-API-Key` protection.
- Added unit tests for price parsing, area/floor/location/PII sanitization, deduplication, and quality/outliers, plus async integration tests for snapshot history, crawler lifecycle (pause/resume/stop), and FastAPI endpoints.

### 2. Files Created or Modified
- `backend/app/crawler/pipelines/{__init__.py,persian.py,sanitizer.py,price.py,area.py,location.py,dedup.py,quality.py,processor.py}`
- `backend/app/crawler/engine.py` (added `should_fetch_ref` district/neighborhood pre-filter hook)
- `backend/app/crawler/scheduler/{__init__.py,worker.py}`
- `backend/app/repositories/{__init__.py,listing_repo.py,snapshot_repo.py,job_repo.py,neighborhood_repo.py,quality_repo.py}`
- `backend/app/services/{__init__.py,crawler_service.py,listing_service.py,statistics_service.py,quality_service.py}`
- `backend/app/schemas/{__init__.py,common.py,crawler.py,listing.py,statistics.py,quality.py,neighborhood.py}`
- `backend/app/api/{__init__.py,deps.py,v1/__init__.py,v1/crawler.py,v1/listings.py,v1/statistics.py,v1/quality.py,v1/neighborhoods.py,v1/router.py}`
- `backend/app/main.py`
- `tests/conftest.py`
- `tests/unit/{test_price_parsing.py,test_area_and_location.py,test_quality_and_outliers.py,test_deduplication.py}`
- `tests/integration/{test_database_and_snapshots.py,test_crawler_lifecycle.py,test_api_endpoints.py}`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed full unit + integration test suite via `.venv\Scripts\pytest.exe tests/ -v`.

### 4. Actual Results
- All `32` automated unit and integration tests passed (`32 passed in 3.91s`) with zero warnings.
- Verified: Rial-to-Toman ÷10 conversion, non-conversion of ambiguous-currency prices (`price_amount=None`), PII phone redaction, historical snapshot price & bedroom diff tracking across v1/v2 runs, near-duplicate flagging, pause/resume/stop background job lifecycle, and REST API compliance rejections (`HTTP 422`).

### 5. Known Limitations
- Dataset export endpoints (`GET /api/v1/export` and `/api/v1/export/preview`) and Flet desktop screens are implemented in Phases 5 and 6.
- Batch IQR outlier detection activates automatically once `>= 8` non-duplicate priced records are present.

### 6. Remaining Tasks
- Phase 5: Flet desktop application (6 screens).
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.


---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs to ensure full compatibility (`ft.run`, `ft.Padding`, `ft.Border`, `page.show_dialog`, `Dropdown.on_select`, `BarChart`/`LineChart`/`PieChart`).
- Built modular desktop UI under `frontend/app/` strictly separated from `backend/` and communicating exclusively via FastAPI HTTP REST (`ApiClient` in `frontend/app/services/api_client.py`).
- Implemented all 6 required screens:
  1. `DashboardPage`: 8 KPI cards + 4 `flet_charts` visualizations driven strictly by `GET /api/v1/statistics`.
  2. `CrawlerConfigPage`: Tehran 22 municipal district multi-select, neighborhood filter, category selector (`apartment_sell` active, v2 categories disabled/marked roadmap), adapter selector (`divar_public_ssr` / `divar_fixture`), collection limits, delay slider clamped to `>= 2.5s`, initial/incremental toggle, compliance notice.
  3. `LiveMonitoringPage`: Job status badge, progress bar, Pause/Resume/Stop controls, live counters, structured log viewer, and non-blocking 2-second async polling (`page.run_task`).
  4. `ListingsExplorerPage`: Search & multi-criteria filter bar (district, neighborhood, price range, area range, bedrooms, year, date) + paginated `DataTable` + inspection modal (`listing_detail_dialog.py`) displaying raw vs. normalized fields and historical price snapshots.
  5. `DataQualityPage`: Aggregated quality cards, quality-flag dropdown filter, flagged listings table, and direct CSV export of flagged subsets.
  6. `DatasetExportPage`: Format selector (`CSV`, `JSON`, `Parquet`), tier selector (`ml_ready`, `cleaned`, `raw`) with explicit anti-leakage notice, filters, schema preview, and file download into `exports/`.
- Added launcher scripts (`scripts/run_backend.py`, `scripts/run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`
- `frontend/app/theme/{__init__.py,tokens.py}`
- `frontend/app/services/{__init__.py,api_client.py}`
- `frontend/app/state/{__init__.py,app_state.py}`
- `frontend/app/components/{__init__.py,kpi_card.py,status_badge.py,charts.py,listing_detail_dialog.py}`
- `frontend/app/pages/{__init__.py,dashboard.py,crawler_config.py,live_monitoring.py,listings_explorer.py,data_quality.py,dataset_export.py}`
- `scripts/{run_backend.py,run_frontend.py}`
- `tests/unit/test_frontend_components.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement across `frontend/` and instantiating all 6 screens, charts, and the listing inspection dialog against mocked REST payloads.

### 4. Actual Results
- `test_frontend_has_zero_backend_imports` and `test_all_six_screens_instantiate_and_render_mock_data` passed cleanly.
- Verified `CrawlerConfigPage` enforces the `>= 2.5s` delay floor and `DatasetExportPage` defaults to leakage-free `ml_ready` Parquet export.

### 5. Known Limitations
- Export buttons in Screens 5 and 6 call `/api/v1/export` and `/api/v1/export/preview`, which are completed in Phase 6.
- Live visual window execution with real FastAPI + PostgreSQL 16 is verified in Phase 7 E2E testing.

### 6. Remaining Tasks
- Phase 6: CSV/JSON/Parquet exports and ML-ready dataset preparation.
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) supporting `csv` (UTF-8 BOM `utf-8-sig`), `json`, and `parquet` (`pyarrow` with Snappy compression and explicit typed schema fallback for empty queries) across three tiers: `raw`, `cleaned`, and `ml_ready`.
- Implemented `GET /api/v1/export` and `GET /api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting filtering by date range, district, neighborhood, property type, minimum quality score, price range, quality flag, `include_raw`, and `exclude_outliers`.
- Enforced strict ML anti-leakage contract on `ml_ready`: sets `price_amount` as target, guarantees zero null `price_amount`/`area_sqm` and zero duplicates, and excludes `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `price_currency`, `price_unit`, `price_type`, `raw_payload`, `description`, and `normalized_description`.
- Added CLI export utility (`scripts/export_dataset.py`) and integration tests verifying round-trip parsing and anti-leakage assertions.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`
- `backend/app/api/v1/export.py`
- `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`
- `tests/integration/test_export_and_ml_readiness.py`
- `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Executed `pytest tests/integration/test_export_and_ml_readiness.py -v` verifying `ml_ready` Parquet via `pyarrow.parquet.read_table`, `raw` JSON preservation of flagged records, `cleaned` UTF-8 BOM CSV round-trip, and empty-filter Parquet schema safety.

### 4. Actual Results
- `test_export_all_formats_and_ml_anti_leakage` passed (`1 passed in 1.86s`).
- Verified zero target leakage columns appear in `ml_ready` exports, while `raw` preserves all 12 fixture records including ambiguous-currency and duplicate rows.

### 5. Known Limitations
- Full Docker Compose packaging (`backend` + `db`), end-to-end live verification against PostgreSQL 16, and `README.md` documentation remain in Phase 7.

### 6. Remaining Tasks
- Phase 7: Final E2E verification, Docker Compose stack, and complete documentation.





