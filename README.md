# Divar Real Estate Data Collector — Tehran Housing Price Prediction Dataset

A production-oriented real estate data engineering and desktop analytics platform built with **FastAPI**, **PostgreSQL 16**, **SQLAlchemy 2 + Alembic**, **Flet**, and **PyArrow/Pandas** for collecting, normalizing, validating, snapshot-tracking, and exporting Tehran residential apartment sale listings from **Divar (`divar.ir`)**.

> **Scope Note (v1):** Focuses exclusively on **Tehran residential apartment sale listings (`apartment_sell`)** for ML dataset preparation (`target = price_amount`). Model training is intentionally out of scope. Architecture and `AdapterRegistry` are cleanly extensible for future rental, mortgage, villa, commercial categories, and additional Iranian real estate platforms.

---

## Compliance & Responsible Data Acquisition

Before writing any crawler logic, a formal feasibility and compliance audit was performed (documented in [`docs/AUDIT_AND_FEASIBILITY.md`](docs/AUDIT_AND_FEASIBILITY.md)):

- **Strict `robots.txt` Enforcement:** Fetches and parses `https://divar.ir/robots.txt` prior to crawling; explicitly blocks `/my-divar/*`, `/new`, `/adminbot`, and `/s/*/*?*q=*`.
- **No Anti-Bot / Auth / CAPTCHA Bypass:** Never circumvents CAPTCHA, authentication gates, Cloudflare/WAF challenges, or rotates proxies. Immediately halts (`status="stopped_restricted"`) on HTTP `401/403/429`, CAPTCHA markers, or `hasSSRUnauthorizedError=True`.
- **Conservative Rate Limiting:** Hard minimum request delay floor of **2.5 seconds** (default **3.5 seconds**) enforced in both Pydantic validation and `Settings`.
- **Privacy & PII Protection:** Never requests seller contact/phone endpoints and automatically redacts Iranian mobile/landline phone numbers embedded inside listing descriptions.
- **Dual Adapter Architecture:**
  - `divar_public_ssr`: Polite public SSR HTML collector (`schema.org/Apartment` JSON-LD + `window.__PRELOADED_STATE__`).
  - `divar_fixture`: Deterministic offline SSR fixture replay adapter for testing, CI, and reproducible demos.

---

## Architecture Overview

Detailed architecture and data-flow diagrams are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

```text
Divar Crawler/
├── backend/app/
│   ├── api/v1/              # FastAPI REST endpoints (crawler, listings, statistics, quality, neighborhoods, export)
│   ├── core/                # Pydantic Settings, structlog JSON logging, X-API-Key security, exception handlers
│   ├── crawler/
│   │   ├── adapters/        # divar_public_ssr & divar_fixture (behind SourceAdapter ABC)
│   │   ├── parsers/         # DivarParser (JSON-LD + __PRELOADED_STATE__ + BS4 fallback)
│   │   ├── pipelines/       # 10-stage normalization, currency, area, location, dedup, quality, PII sanitizer
│   │   ├── scheduler/       # Non-blocking asyncio background worker (CrawlerWorkerManager)
│   │   ├── engine.py        # Pause/Resume/Stop, incremental seen-ID stop, error reporting
│   │   ├── policy.py        # robots.txt checker, delay floor, restriction detector
│   │   └── registry.py      # AdapterRegistry & category metadata
│   ├── database/            # Async SQLAlchemy engine, portable Base, Tehran 22-district seed
│   ├── models/              # sources, neighborhoods, listings, listing_snapshots, collection_jobs, collection_logs, data_quality_reports
│   ├── repositories/        # Transaction-safe upsert + append-only snapshot diffing
│   ├── schemas/             # Pydantic v2 request/response schemas
│   ├── services/            # Crawler, Listing, Statistics, Quality, Export services
│   └── utils/               # Persian/Arabic normalization & pure-Python Jalali calendar parser
├── frontend/app/            # Independent Flet Desktop App (REST-only communication via httpx)
│   ├── components/          # KPI cards, status badges, flet_charts widgets, inspection modal
│   ├── pages/               # All 6 screens: Dashboard, Config, Monitor, Explorer, Quality, Export
│   ├── services/api_client.py
│   ├── state/app_state.py
│   └── theme/tokens.py
├── migrations/              # Alembic migrations (0001_initial_schema)
├── scripts/                 # audit_divar.py, seed_neighborhoods.py, run_backend.py, run_frontend.py, verify_e2e.py, export_dataset.py
├── tests/                   # Unit, integration, and fixture suites (pytest + pytest-asyncio)
├── docker/                  # backend.Dockerfile & backend requirements
├── docs/                    # Audit, Architecture, ML/Outlier Policy, Phase Reports
└── docker-compose.yml       # PostgreSQL 16 + FastAPI Backend
```

---

## Quick Start (Docker Compose — Recommended)

1. **Copy environment template:**
   ```bash
   cp .env.example .env
   ```
   *(Default host PostgreSQL port in `.env.example` and `docker-compose.yml` is `5433` to avoid colliding with any local Postgres instance on `5432`, while container-to-container communication uses `db:5432`.)*

2. **Start PostgreSQL 16 and FastAPI Backend:**
   ```bash
   docker compose up -d --build
   ```
   This automatically starts `postgres:16-alpine`, runs `alembic upgrade head`, seeds `sources` + Tehran `neighborhoods`, and serves FastAPI on `http://127.0.0.1:8000` (Swagger UI at `http://127.0.0.1:8000/docs`).

3. **Launch the Flet Desktop Dashboard (Local Python `.venv`):**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate      # On Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python scripts/run_frontend.py
   ```

---

## Local Development Setup (Without Docker Backend Container)

1. **Start PostgreSQL 16 database container only:**
   ```bash
   docker compose up -d db
   ```
2. **Create `.venv`, install packages, migrate, and seed:**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   alembic upgrade head
   python scripts/seed_neighborhoods.py --sync-divar
   ```
3. **Run FastAPI backend & Flet desktop UI in two terminals:**
   ```bash
   python scripts/run_backend.py
   python scripts/run_frontend.py
   ```

---

## REST API Endpoints

Interactive OpenAPI/Swagger documentation is available at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | API and PostgreSQL connectivity status |
| `POST` | `/api/v1/crawler/start` | Launch non-blocking background collection job |
| `POST` | `/api/v1/crawler/pause` | Pause running job |
| `POST` | `/api/v1/crawler/resume` | Resume paused job |
| `POST` | `/api/v1/crawler/stop` | Request graceful stop |
| `GET` | `/api/v1/crawler/status` | Live worker state, active/latest job counters, recent logs |
| `GET` | `/api/v1/crawler/jobs` | List historical collection jobs |
| `GET` | `/api/v1/crawler/jobs/{job_id}` | Job detail + structured logs |
| `GET` | `/api/v1/listings` | Filterable, paginated listings search |
| `GET` | `/api/v1/listings/{listing_id}` | Full record + raw fields + historical snapshot timeline |
| `GET` | `/api/v1/statistics` | Dashboard KPIs & chart series |
| `GET` | `/api/v1/data-quality` | Live quality flags breakdown, latest report, flagged rows |
| `GET` | `/api/v1/neighborhoods` | Tehran neighborhoods, municipal districts, listing counts & avg price/sqm |
| `GET` | `/api/v1/export/preview` | Preview row count, columns, and anti-leakage metadata |
| `GET` | `/api/v1/export` | Export `raw`, `cleaned`, or `ml_ready` as `csv`, `json`, or `parquet` |

When `API_KEY` is set in `.env`, all `/api/v1/*` routes require header `X-API-Key: <API_KEY>`.

---

## Machine Learning Dataset Tiers & Anti-Leakage Guarantee

See [`docs/OUTLIER_AND_ML_POLICY.md`](docs/OUTLIER_AND_ML_POLICY.md) for the complete specification:

- **`raw`:** All collected records (including invalid, ambiguous-currency, duplicate, and suspicious rows) with quality flags intact.
- **`cleaned`:** Excludes blocking structural defects (`missing_price`, `invalid_price`, `ambiguous_currency`, `invalid_area`, `duplicate_listing`); preserves flagged outliers by default unless `exclude_outliers=true`.
- **`ml_ready`:** Target variable is **`price_amount` (Toman)**. Strictly excludes **`price_per_sqm`**, **`price_per_sqm_raw`**, **`price_raw`**, `raw_payload`, and `description` (keeps `description_length`) to prevent target leakage.

CLI export example:
```bash
python scripts/export_dataset.py --tier ml_ready --format parquet --out exports/tehran_ml.parquet
```

---

## Running Tests & Verification

```bash
# Run full unit & integration suite
pytest tests/ -v

# Re-run polite robots.txt audit
python scripts/audit_divar.py --robots-only

# Run live E2E verification against running FastAPI + PostgreSQL 16
python scripts/verify_e2e.py --base-url http://127.0.0.1:8000
```

---

## Standalone Windows Desktop App (`.exe`) & GitHub Releases

The repository includes [`.github/workflows/build-windows-exe.yml`](.github/workflows/build-windows-exe.yml), which automatically packages the Flet desktop frontend into a standalone Windows x64 executable (`HomeScopeAI-windows-x64.exe`) and publishes it directly to **GitHub Releases**:

- **Automatic on `main` push:** Any push touching `frontend/**`, `scripts/run_frontend.py`, `scripts/build_windows_exe.py`, `requirements-frontend.txt`, or `pyproject.toml` builds and updates the rolling **`latest`** GitHub Release.
- **Versioned Releases:** Pushing a Git tag matching `v*` (e.g. `git tag v0.2.0 && git push origin v0.2.0`) or triggering **Actions → Build & Release Windows Desktop (.exe) → Run workflow** publishes a permanent versioned release.
- **Zero-config end-user setup:** Users download `HomeScopeAI-windows-x64.exe` from the repository's **Releases** page, double-click it, and click the **Settings (gear)** icon in the sidebar (or place a `.env` next to the `.exe`) to configure `API_BASE_URL` and `API_KEY`.
- *(Optional)* Set a non-secret GitHub Actions repository variable `DEFAULT_API_BASE_URL` (under **Settings → Secrets and variables → Actions → Variables**) to pre-fill your backend URL in released binaries (never store `API_KEY` in binaries).

To build the `.exe` locally on Windows:

```powershell
pip install -r requirements-frontend.txt
python scripts/build_windows_exe.py
# Output: dist/release/HomeScopeAI-windows-x64.exe + .sha256
```
