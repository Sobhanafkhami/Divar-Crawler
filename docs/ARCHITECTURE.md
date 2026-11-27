# System Architecture — Divar Real Estate Data Collector

## 1. High-Level Modular Design

The application enforces strict decoupling across four independent layers:

```
+---------------------------------------------------------------+
|                  Flet Desktop Application                     |
|  (Dashboard | Config | Monitor | Explorer | Quality | Export) |
|         * Zero direct DB or crawler imports *                 |
+-------------------------------+-------------------------------+
                                | Async HTTP REST (httpx)
                                v
+---------------------------------------------------------------+
|                     FastAPI REST Backend                      |
|   /api/v1/crawler/*  /listings/*  /statistics  /data-quality  |
|   /api/v1/neighborhoods  /api/v1/export  /health              |
+-------+---------------------------------------+---------------+
        |                                       |
        | Async Background Worker               | SQLAlchemy 2.x Async
        v                                       v
+---------------------------+     +-----------------------------+
|      Crawler Engine       |     |       PostgreSQL 16         |
|  - RobotsComplianceChecker|     |  - sources                  |
|  - AdapterRegistry        |     |  - neighborhoods            |
|    * divar_public_ssr     |     |  - listings                 |
|    * divar_fixture        |     |  - listing_snapshots        |
|  - DivarParser (BS4+JSON) |     |  - collection_jobs          |
|  - 10-Stage Data Pipeline |     |  - collection_logs          |
+---------------------------+     |  - data_quality_reports     |
                                  +-----------------------------+
```

## 2. Background Job Lifecycle

- `POST /api/v1/crawler/start` validates configuration (enforcing `request_delay >= 2.5s`), creates a `collection_jobs` database record, and launches an `asyncio.Task` managed by `CrawlerWorkerManager`.
- FastAPI returns `202 Accepted` immediately so the main event loop is never blocked.
- Inside the background task, `CrawlerEngine` respects `pause_event` (`asyncio.Event`) and `stop_event`, emits structured logs to `collection_logs`, updates counters atomically, runs the 10-stage normalization/validation pipeline on every discovered listing, executes transaction-safe upserts + snapshot appends, and generates a `DataQualityReport` on job completion.
- On FastAPI shutdown, `CrawlerWorkerManager.shutdown()` signals any active job to stop cleanly and disposes the async engine pool.

## 3. Historical Snapshot Model

- `listings` stores the latest normalized and raw state per `(source, listing_id)`.
- `listing_snapshots` is append-only:
  - First collection writes an initial snapshot (`price_changed=False`, `attributes_changed=False`).
  - Subsequent observations compare `(price_amount, area_sqm, bedrooms, construction_year, floor_number, total_floors, elevator, parking, storage, balcony)` against the previous observation, compute `price_delta` and `changed_fields`, append a new snapshot row, and increment `observation_count`.
  - Missing listings are **never** marked as sold; only `last_seen_at` and `is_active_hint` reflect last observation timestamps.

## 4. Extensibility for Future Versions

- **Categories:** `CrawlConfig.category` uses a canonical registry (`apartment_sell` enabled; `apartment_rent`, `apartment_mortgage`, `villa_sell`, `commercial_sell` cleanly scaffolded with explicit currency/rent field support).
- **Adapters & Platforms:** `SourceAdapter` defines a clean interface (`discover_listing_refs`, `fetch_listing_detail`, `healthcheck`). Future adapters (`kenar_api`, `sheypoor_ssr`, `kilid_ssr`) register into `AdapterRegistry` without touching the API, pipeline, database schema, or Flet UI.
