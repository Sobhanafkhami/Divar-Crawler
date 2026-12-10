# Machine Learning Dataset Preparation & Outlier Policy

## 1. Target Variable & Anti-Leakage Contract

- **Primary Target Variable:** `price_amount` (normalized residential apartment sale price in **Toman**, stored as `BIGINT`).
- **Target Leakage Prevention (`dataset_type = "ml_ready"`):**
  - `price_per_sqm` is computed directly from `price_amount / area_sqm` (or extracted alongside total price). Including `price_per_sqm`, `price_per_sqm_raw`, or `price_raw` as features when predicting `price_amount` causes deterministic target leakage.
  - Therefore, the **`ml_ready` export strictly EXCLUDES:**
    - `price_per_sqm`
    - `price_per_sqm_raw`
    - `price_raw`
    - `price_currency`, `price_unit`, `price_type`
    - `raw_payload`
    - `description` and `normalized_description` by default (retains `description_length`; pass `include_description=true` / `--include-description` to opt-in to PII-sanitized `description` and `normalized_description` for NLP models while still strictly blocking price leakage columns)
    - `duplicate_of_listing_id`
- **Included ML-Ready Features:**
  - `listing_id`, `source`, `published_at`, `collected_at`
  - `district`, `district_number`, `neighborhood`
  - `latitude`, `longitude`, `geo_precision`
  - `area_sqm`, `bedrooms`, `construction_year`, `floor_number`, `total_floors`
  - `elevator`, `parking`, `storage`, `balcony`
  - `description_length`, `quality_score`
  - **Target:** `price_amount`

---

## 2. Three Dataset Tiers

| Export Tier (`dataset_type`) | Intended Use | Record Filtering | Raw Fields Included |
|---|---|---|---|
| `raw` | Auditing, parser debugging, full provenance | None (all collected records, including invalid/duplicate/suspicious) | Yes (unless `include_raw=false`) |
| `cleaned` | Exploratory analytics, price/sqm market charts | Excludes blocking structural defects (`missing_price`, `invalid_price`, `ambiguous_currency`, `invalid_area`, `duplicate_listing`); preserves flagged outliers by default unless `exclude_outliers=true` | Optional (`include_raw`) |
| `ml_ready` | Supervised regression modeling (`target = price_amount`) | Same validity filter as `cleaned` + strict non-null `price_amount` & `area_sqm` + zero duplicates + optional `exclude_outliers` | **Never** (anti-leakage enforced) |

---

## 3. Documented Outlier Policy (Never Silently Delete)

1. **Preservation Guarantee:** Suspicious or extreme records are **never deleted** during collection or normalization. Every record stays in PostgreSQL with explicit `quality_flags`.
2. **Two-Layer Outlier Detection on `price_amount` and `price_per_sqm`:**
   - **Layer A — Configurable Domain Bounds (Tehran Residential Apartment Sales):**
     - `area_sqm`: `[15.0, 2000.0]` sqm -> outside raises `invalid_area`.
     - `price_amount`: `[300,000,000, 1,000,000,000,000]` Toman (300M to 1T Toman) -> outside raises `invalid_price` (if `<= 0`) or `suspicious_price`.
     - `price_per_sqm`: `[15,000,000, 1,500,000,000]` Toman/sqm (15M to 1.5B Toman/sqm) -> outside raises `suspicious_price`.
   - **Layer B — Distribution-Based IQR Check (Per Collection Batch / City Dataset):**
     - When a batch has `>= 8` priced records, compute Q1, Q3, and `IQR = Q3 - Q1` on `price_per_sqm`.
     - Records outside `[Q1 - k * IQR, Q3 + k * IQR]` (default `k = 3.0`, conservative extreme-outlier fence) are tagged with `suspicious_price`.
3. **Cross-Field Consistency Check:**
   - If the listing displays both `"قیمت کل"` and `"قیمت هر متر"`, compare `displayed_price_per_sqm` against `price_amount / area_sqm`. Discrepancy `> 10%` adds `price_per_sqm_mismatch` so analysts can inspect unit-entry typos (e.g., seller entered Rial or forgot a zero).
4. **Export Control:**
   - Analysts can inspect all `suspicious_price` records in the Data Quality screen or export `cleaned`/`ml_ready` with `exclude_outliers=false` (retain with `is_outlier` / `quality_score`) or `exclude_outliers=true` for baseline modeling.
