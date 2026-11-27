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
