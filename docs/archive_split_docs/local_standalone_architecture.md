# Local Standalone Architecture

This document defines the near-term target architecture for the Zatisi Group analytical app.

The company does not currently want to build a cloud database or online ETL platform. The practical target is therefore a standalone local Streamlit application that can:

- Store data in a local analytical database.
- Let a user import new source-system export batches.
- Validate and deduplicate incoming data.
- Match source-system customer IDs to internal customer records.
- Incrementally extend the local analytical database.
- Recalculate customer features, churn scores, segments, and the marketing mart.
- Provide a Streamlit UI for marketing analytics and campaign export.

## Target Flow

```text
Apetee / POS / Mailkit CSV exports
        |
        v
Streamlit import page
        |
        v
Import preview and validation
        |
        v
User confirms import
        |
        v
Local raw import storage
        |
        v
Staging normalization
        |
        v
Deduplication and customer matching
        |
        v
Local analytical database
        |
        v
Customer features
        |
        v
ML scoring and segmentation
        |
        v
Marketing mart
        |
        v
Streamlit dashboards and exports
```

## Local Database Choice

The recommended near-term database is DuckDB.

Why DuckDB:

- It is a single local file.
- It works well for analytical tables.
- It can read and write CSV/Parquet easily.
- It supports SQL and can behave like a small local warehouse.
- It is easier to migrate conceptually to SQL Server or a cloud warehouse later than a pile of standalone CSV files.

Suggested database file:

```text
data/zatisi_analytics.duckdb
```

Optional fallback:

- SQLite is acceptable for simple local storage, but DuckDB is better for analytical workloads.

## Local Storage Layout

Recommended local structure:

```text
data/
  raw/
    legacy_demo_files/

  imports/
    incoming/
    archived/
    rejected/

  warehouse/
    zatisi_analytics.duckdb

  artifacts/
    models/
    reports/
    exports/
```

The current project can keep using `data/raw` and `data/processed` during migration. The new structure should be introduced gradually.

## Main Application Areas

### Data Import

Used by an analyst or authorized marketing/admin user.

Responsibilities:

- Upload CSV files or a ZIP archive.
- Select or auto-detect source system and file type.
- Preview parsed rows.
- Validate schema and required fields.
- Detect duplicates.
- Report rejected rows.
- Confirm or cancel import.

### Data Quality And Import History

Used by an analyst/admin user.

Responsibilities:

- Show previous import batches.
- Show row counts, rejected counts, duplicate counts, and warnings.
- Show latest successful data refresh.
- Allow export of validation reports.

### Marketing Analytics

Used by the marketing team.

Responsibilities:

- Dashboard KPIs.
- Churn risk explorer.
- Segment explorer.
- Customer detail.
- Campaign audience builder.
- CSV export for selected audience.

### Customer Identity And Matching

Used mostly by an analyst/admin workflow, not everyday marketing users.

Responsibilities:

- Maintain mapping between source-system IDs and internal customers.
- Add or update newly discovered customers.
- Track uncertain matches for review.
- Store exclusion flags such as non-Czech resident or not contactable.

## Database Layers

### Import Metadata

Tracks each user-triggered import.

Example tables:

- `import_batches`
- `import_files`
- `import_validation_results`
- `import_rejected_rows`

### Raw Import Layer

Stores source records as received, with batch metadata.

Example tables:

- `raw_apetee_reservations`
- `raw_pos_orders`
- `raw_mailkit_sends`
- `raw_mailkit_responses`
- `raw_mailkit_bounces`

### Staging Layer

Normalizes source-specific data into consistent typed tables.

Example tables:

- `stg_reservations`
- `stg_orders`
- `stg_mailkit_sends`
- `stg_mailkit_responses`
- `stg_mailkit_bounces`

### Identity Layer

Manages customers and source-system ID mappings.

Example tables:

- `customers`
- `customer_source_ids`
- `customer_match_review`
- `customer_exclusions`

### Core Analytical Layer

Represents business entities.

Example tables:

- `core_customers`
- `core_reservations`
- `core_orders`
- `core_order_items`
- `core_campaigns`
- `core_email_sends`
- `core_email_responses`
- `core_email_bounces`

### Feature Layer

Stores customer-level analytical features.

Example tables:

- `features_customer_daily`
- `features_customer_reservations`
- `features_customer_orders`
- `features_customer_email`

### ML And Segmentation Layer

Stores model outputs and business segments.

Example tables:

- `ml_customer_churn_scores`
- `customer_behavior_segments`
- `customer_campaign_recommendations`

### Marketing Mart

Stable table consumed by Streamlit.

Example table:

- `mart_customer_marketing`

## Near-Term Implementation Strategy

Do not rewrite everything at once.

Recommended sequence:

1. Keep the current CSV demo working.
2. Add a local database module.
3. Add import metadata tables.
4. Implement batch import for one source first, probably orders or reservations.
5. Port current preparation logic into staging transformations.
6. Add structured validations and duplicate checks.
7. Add customer matching tables.
8. Build the marketing mart from the local database.
9. Point Streamlit data access at the mart.
10. Gradually replace `data/processed/*.csv` as the app backend.

## Future Upgrade Path

If the company later wants shared infrastructure:

- DuckDB tables can be mapped to SQL Server tables.
- Batch import can become scheduled ETL.
- Streamlit can read from SQL Server instead of the local database file.
- The same staging/core/features/mart contracts can remain mostly unchanged.
