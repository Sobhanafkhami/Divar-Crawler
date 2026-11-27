# Development Phase Reports

---

## Phase 1: Audit and Research

### 1. What Was Implemented
- Audited the local Windows environment (Python 3.15.2, pip 26.2.2, Docker Desktop 29.9.3 / Compose v5.7.0, Git repository on `main`).
- Created an isolated Python 3.15 virtual environment (`.venv`) and verified binary wheel installation for all backend, crawler, export, testing, and Flet desktop dependencies.
- Conducted a polite, read-only technical and compliance audit of `divar.ir` (`robots.txt`, Terms of Service, Kenar Divar Open Platform, `divar.ir/s/tehran/buy-apartment`, `divar.ir/v/<token>`, and `map.divarcdn.com/places-web.json`).
- Documented feasibility findings, decoupled architecture, ML target leakage prevention & outlier treatment policy, environment template, and reproducible audit script.

### 2. Files Created or Modified
- `.gitignore`, `.env.example`, `requirements.txt`, `pyproject.toml`
- `docs/{AUDIT_AND_FEASIBILITY.md,ARCHITECTURE.md,OUTLIER_AND_ML_POLICY.md,PHASE_REPORTS.md}`
- `scripts/audit_divar.py`

### 3. Tests Performed
- `.venv\Scripts\python.exe -m pip check`
- `.venv\Scripts\python.exe scripts/audit_divar.py --robots-only`
- Live read-only SSR metadata inspection across `divar.ir/robots.txt`, `divar.ir/s/tehran/buy-apartment`, `divar.ir/v/gawDXj5n`, and `map.divarcdn.com/places-web.json`.

### 4. Actual Results
- `pip check` reported zero broken requirements.
- `divar.ir/robots.txt` returned HTTP 200 disallowing `/my-divar/*`, `/new`, `/s/*/*?*q=*`, and `/adminbot`, while permitting public listing browse and detail pages.
- Verified structured SSR data (`schema.org/Apartment` JSON-LD + `window.__PRELOADED_STATE__.currentPost.post` + 453 Tehran neighborhoods in `places-web.json`).

### 5. Known Limitations
- Divar ToS prohibits automated bulk scraping and contact data harvesting; Kenar Divar API requires developer registration and OAuth scopes.
- Deep browse pages (`?page=2+`) and some neighborhood URLs intermittently return empty SSR SPA shells (`nb.listWidgets == []`) from Sotoon CDN.
- Divar `district_persian` corresponds to neighborhoods rather than Tehran's 22 municipal districts (`منطقه ۱`–`منطقه ۲۲`).

### 6. Remaining Tasks
- Phases 2–7.

---

## Phase 2: Backend Foundation

### 1. What Was Implemented
- Implemented `Settings` configuration (`backend/app/core/config.py`), `structlog` logging (`logging.py`), optional `X-API-Key` security (`security.py`), and standardized exception handlers (`exceptions.py`).
- Implemented all 7 PostgreSQL ORM models (`sources`, `neighborhoods`, `listings`, `listing_snapshots`, `collection_jobs`, `collection_logs`, `data_quality_reports`) with `UniqueConstraint("source", "listing_id")`, `BIGINT` pricing columns, and composite indexes.
- Created Alembic environment (`alembic.ini`, `migrations/env.py`, `0001_initial_schema.py`).
- Built Persian text/digit normalizer (`backend/app/utils/persian_text.py`), curated Tehran 22-district reference map (`tehran_neighborhoods.py`), idempotent seed (`seed.py`, `scripts/seed_neighborhoods.py`), Docker Compose `db` service (`postgres:16-alpine` on host port `5433` to avoid colliding with pre-existing `postgres_db` on `5432`), and FastAPI `/health`.

### 2. Files Created or Modified
- `backend/__init__.py`, `backend/app/{__init__.py,main.py}`
- `backend/app/core/{__init__.py,config.py,logging.py,security.py,exceptions.py}`
- `backend/app/database/{__init__.py,base.py,session.py,tehran_neighborhoods.py,seed.py}`
- `backend/app/models/{__init__.py,source.py,neighborhood.py,listing.py,listing_snapshot.py,collection_job.py,collection_log.py,data_quality_report.py}`
- `backend/app/utils/{__init__.py,persian_text.py}`
- `alembic.ini`, `migrations/{env.py,script.py.mako,versions/0001_initial_schema.py}`, `scripts/seed_neighborhoods.py`, `docker-compose.yml`

### 3. Tests Performed
- Started PostgreSQL 16 via `docker compose up -d db`, executed `alembic upgrade head`, ran `scripts/seed_neighborhoods.py --sync-divar` (plus idempotency re-run), verified `/health` against PostgreSQL 16, and inspected tables with `psql`.

### 4. Actual Results
- Installed `greenlet==3.5.6` binary wheel required by `sqlalchemy[asyncio]`.
- `alembic upgrade head` created all 7 tables + `alembic_version`.
- `seed_neighborhoods.py --sync-divar` inserted `sources=1` and `neighborhoods=525` (`232` mapped to districts 1–22); re-run added `0` duplicates.
- `/health` returned HTTP `200` with `{"status": "ok", "database": "connected"}`.

### 5. Known Limitations
- 293 extra entries imported from `places-web.json` intentionally keep `district=NULL` until verified.

### 6. Remaining Tasks
- Phases 3–7.

---

## Phase 3: Crawler Engine

### 1. What Was Implemented
- Implemented pure-Python Jalali calendar conversion and Divar publish timestamp parser (`backend/app/utils/jalali.py`).
- Implemented modular crawler abstractions (`base.py`), `RobotsComplianceChecker` + hard rate limits + CAPTCHA/403/429 halt rules (`policy.py`), `DivarParser` (`parsers/divar_parser.py`), `DivarPublicSSRAdapter` (`adapters/divar_ssr.py`), `DivarFixtureAdapter` (`adapters/divar_fixture.py`), `AdapterRegistry` (`registry.py`), and cooperative async `CrawlerEngine` (`engine.py`).
- Generated sanitized Divar SSR HTML fixtures (`12` v1 + `2` v2 snapshot update fixtures) and wrote Phase 3 unit tests.

### 2. Files Created or Modified
- `backend/app/utils/jalali.py`, `backend/app/core/exceptions.py`
- `backend/app/crawler/{__init__.py,base.py,policy.py,registry.py,engine.py}`
- `backend/app/crawler/parsers/{__init__.py,divar_parser.py}`
- `backend/app/crawler/adapters/{__init__.py,divar_ssr.py,divar_fixture.py}`
- `scripts/generate_test_fixtures.py`, `tests/fixtures/...`, `tests/unit/{test_persian_and_jalali.py,test_policy_and_robots.py,test_divar_parser.py}`

### 3. Tests Performed
- Executed `pytest tests/unit/test_persian_and_jalali.py tests/unit/test_policy_and_robots.py tests/unit/test_divar_parser.py -v`.
- Executed a single polite live parse smoke verification via `DivarPublicSSRAdapter` (`limit=1, request_delay_sec=3.5`).

### 4. Actual Results
- All `11` Phase 3 unit tests passed with zero warnings.
- Live smoke test parsed `https://divar.ir/s/tehran/buy-apartment` (`24` listing refs) and extracted full metadata for `waFcj2Ey`.

### 5. Known Limitations
- Deep pagination (`?page=2+`) intermittently returns empty SSR shells; `CrawlerEngine` detects and stops gracefully.

### 6. Remaining Tasks
- Phases 4–7.

---

## Phase 4: Data Pipeline, Historical Snapshots, and REST API

### 1. What Was Implemented
- Implemented the 10-stage normalization and validation pipeline (`backend/app/crawler/pipelines/`): Persian/Arabic char/numeral normalization, room-word parser, PII phone redactor (`sanitizer.py`), strict Toman/Rial converter without silent unit guessing (`price.py`), area/year/floor normalizer (`area.py`), Tehran location resolver (`location.py`), SHA-256 content-fingerprint deduplication (`dedup.py`), domain-bound + batch IQR outlier evaluation (`quality.py`), and `ListingProcessor` (`processor.py`).
- Implemented repositories (`listing_repo.py`, `snapshot_repo.py`, `job_repo.py`, `neighborhood_repo.py`, `quality_repo.py`), background `CrawlerWorkerManager`, services (`crawler_service.py`, `listing_service.py`, `statistics_service.py`, `quality_service.py`), Pydantic v2 schemas, and FastAPI v1 REST endpoints.

### 2. Files Created or Modified
- `backend/app/crawler/pipelines/*.py`, `backend/app/crawler/scheduler/worker.py`
- `backend/app/repositories/*.py`, `backend/app/services/*.py`, `backend/app/schemas/*.py`, `backend/app/api/v1/*.py`, `backend/app/main.py`
- `tests/conftest.py`, `tests/unit/{test_price_parsing.py,test_area_and_location.py,test_quality_and_outliers.py,test_deduplication.py}`, `tests/integration/{test_database_and_snapshots.py,test_crawler_lifecycle.py,test_api_endpoints.py}`

### 3. Tests Performed
- Executed `pytest tests/ -v`.

### 4. Actual Results
- All `32` unit and integration tests passed (`32 passed in 3.91s`), verifying Rial÷10 conversion, ambiguous-currency rejection, PII redaction, append-only price/attribute snapshot tracking, duplicate flagging, and pause/resume/stop job lifecycle.

### 5. Known Limitations
- Dataset export endpoints and Flet desktop screens implemented in Phases 5 and 6.

### 6. Remaining Tasks
- Phases 5–7.

---

## Phase 5: Flet Desktop Application

### 1. What Was Implemented
- Introspected `flet==1.1.4` and `flet_charts==1.1.4` APIs and built the standalone Flet desktop application under `frontend/app/` communicating strictly over HTTP REST via `ApiClient`.
- Built all 6 screens (`DashboardPage`, `CrawlerConfigPage`, `LiveMonitoringPage`, `ListingsExplorerPage`, `DataQualityPage`, `DatasetExportPage`) plus `open_listing_detail_dialog`, KPI cards, status badges, `flet_charts` visualizations, and launcher scripts (`run_backend.py`, `run_frontend.py`).

### 2. Files Created or Modified
- `frontend/__init__.py`, `frontend/app/{__init__.py,main.py}`, `frontend/app/theme/*`, `frontend/app/services/*`, `frontend/app/state/*`, `frontend/app/components/*`, `frontend/app/pages/*`
- `scripts/{run_backend.py,run_frontend.py}`, `tests/unit/test_frontend_components.py`

### 3. Tests Performed
- Executed `pytest tests/unit/test_frontend_components.py -v` verifying AST-level zero-backend-import enforcement and instantiating all 6 screens, charts, and inspection modal.

### 4. Actual Results
- All `34` tests passed (`34 passed in 4.29s`).

### 5. Known Limitations
- Desktop rendering relies on `flet-desktop` runtime on the host machine while backend API runs locally or in Docker.

### 6. Remaining Tasks
- Phases 6–7.

---

## Phase 6: Dataset Export & Machine Learning Readiness

### 1. What Was Implemented
- Implemented `ExportService` (`backend/app/services/export_service.py`) and `/api/v1/export` + `/api/v1/export/preview` (`backend/app/api/v1/export.py`) supporting `csv` (`utf-8-sig`), `json`, and `parquet` (`pyarrow`) across `raw`, `cleaned`, and `ml_ready` tiers.
- Enforced strict anti-leakage contract on `ml_ready` (target `price_amount`, excluding `price_per_sqm`, `price_per_sqm_raw`, `price_raw`, `raw_payload`, and `description`).
- Added `scripts/export_dataset.py` and `tests/integration/test_export_and_ml_readiness.py`.

### 2. Files Created or Modified
- `backend/app/services/export_service.py`, `backend/app/api/v1/export.py`, `backend/app/api/v1/router.py`
- `scripts/export_dataset.py`, `tests/integration/test_export_and_ml_readiness.py`

### 3. Tests Performed
- Executed `pytest tests/ -v`.

### 4. Actual Results
- All `35` tests passed (`35 passed in 5.96s`), confirming Parquet/CSV/JSON round-trip integrity and ML anti-leakage enforcement.

### 5. Known Limitations
- Final Docker packaging, live PostgreSQL 16 E2E run, and documentation finalized in Phase 7.

### 6. Remaining Tasks
- Phase 7.

---

## Phase 7: Final Testing, E2E Verification & Docker Deployment

### 1. What Was Implemented
- Created production backend container packaging (`docker/backend.Dockerfile`, `docker/requirements-backend.txt`) and full two-service `docker-compose.yml` (`db` PostgreSQL 16 + `backend` FastAPI with automatic `alembic upgrade head`, seed, and healthchecks).
- Created comprehensive live E2E verification script (`scripts/verify_e2e.py`) and complete project documentation (`README.md`).
- Added `test_api_key_access_control` verifying `X-API-Key` HTTP `401`/`200` enforcement and deduplicated `docs/PHASE_REPORTS.md`.

### 2. Files Created or Modified
- `docker/backend.Dockerfile`, `docker/requirements-backend.txt`, `docker-compose.yml`
- `scripts/verify_e2e.py`, `README.md`
- `tests/integration/test_api_endpoints.py`, `docs/PHASE_REPORTS.md`

### 3. Tests Performed
- Built and started the Docker Compose stack (`homescope_divar_pg16` + `homescope_divar_api`) and verified both services reported `healthy`.
- Executed `scripts/verify_e2e.py` against live Dockerized FastAPI + PostgreSQL 16 (running fixture v1 + v2 snapshot diff jobs, checking statistics, quality, neighborhoods, and validating Parquet/CSV/JSON exports).
- Cleared test fixture rows from PostgreSQL 16 and executed a polite live Divar smoke job (`adapter="divar_public_ssr", limit=2, max_pages=1, request_delay_sec=3.5`) via `frontend.app.services.api_client.ApiClient`.
- Executed the full automated test suite (`pytest tests/ -v`).

### 4. Actual Results
- Dockerized E2E run succeeded against PostgreSQL 16: `v1` processed `12` records (`7` valid, `5` rejected), `v2` updated `2` records, `fixTok01` tracked `2` snapshots with `latest_price_delta = +1,450,000,000` Toman, and `ml_ready` Parquet export contained `8` rows with zero leakage columns (`price_per_sqm` / `price_raw` excluded).
- Live polite Divar smoke run (`job_282702ed7152`) discovered `24` listings, processed `2` (`waJU3pg-` in `جیحون` -> `منطقه 10`, `41.0` sqm, `10.5B` Toman valid; `ga6b6iPU` in `گلستان (شهرک راه آهن)` -> `6.0` sqm flagged `invalid_area` + `incomplete_location`), with `0` errors.
- Full pytest suite: `36 passed` across all unit and integration tests.

### 5. Known Limitations
- Desktop GUI rendering (`scripts/run_frontend.py`) runs natively on the host OS via `flet-desktop` connecting to `http://127.0.0.1:8000` rather than inside a headless Linux container.
- Live PostgreSQL container uses host port `5433` by default in `.env.example` / `docker-compose.yml` to avoid conflicting with pre-existing local PostgreSQL services on `5432`.

### 6. Remaining Tasks
- None — all 7 development phases are complete and verified.
