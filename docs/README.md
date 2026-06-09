# Documentation

This folder contains the current source-of-truth documentation for the local Zatisi analytical app.

Older split documents from the demo/design phase are archived in:

```text
docs/archive_split_docs/
```

Use the archived files only as historical context. The documents below are the maintained documentation set.

## Current Documents

| Document | Purpose |
| --- | --- |
| [00_system_overview.md](00_system_overview.md) | Big-picture explanation of the app, architecture, runtime flow, and tech stack |
| [01_database_and_lineage.md](01_database_and_lineage.md) | DuckDB warehouse layers, main tables, relationships, and data lineage |
| [02_imports_and_source_contracts.md](02_imports_and_source_contracts.md) | Monthly import workflow and required CSV structure for Apetee, SEPTIM/POS, and Mailkit |
| [03_ml_and_scoring.md](03_ml_and_scoring.md) | Current demo scoring layer and what must change for the final ML model |
| [04_backlog_and_cleanup.md](04_backlog_and_cleanup.md) | Known gaps, business decisions, technical cleanup, and next development steps |
| [technical_report.html](technical_report.html) | English technical report draft for submission/defense |

## Current Architecture In One Picture

```text
Source CSV exports
  Apetee reservations
  SEPTIM/POS visits and order items
  Mailkit email activity
        |
        v
Streamlit import UI / CLI import
        |
        v
DuckDB local analytical warehouse
  import metadata
  staging
  core analytical layer
  customer features
  demo ML scores
  marketing mart
        |
        v
Streamlit marketing analytics UI
```

## Current Status

The data layer is usable as the shared baseline for further UI and ML work.

Current verified row counts after the latest local refresh:

```text
core_customers:             14,723
features_customer_current:  14,723
ml_customer_churn_scores:   14,723
mart_customer_marketing:    14,723
```

Important current rule:

```text
A customer enters analytics only through Apetee reservations or SEPTIM/POS visits.
Mailkit is loaded as email activity/reference data only.
Mailkit-only IDs do not create customers or mart rows.
```

## What Is Still Transitional

The ML layer currently uses trained model files through a compatibility adapter.

The active scoring path is:

```text
src/modeling/score_customers_from_features.py
```

Legacy CSV-based modeling scripts remain in `src/modeling/` only as reference for the future ML redesign. See `src/modeling/README.md`.

The final ML layer should be built later on historical feature snapshots and a clearly defined return/churn target.

## Current Cleanup Note

Legacy demo scripts that generated/check old CSV outputs were moved out of the main runtime path:

```text
archive/legacy_demo_scripts/
```

The current application path is:

```text
app/
src/database/
src/imports/
src/pipelines/
src/transformations/
src/modeling/score_customers_from_features.py
```

The old DuckDB bootstrap-from-CSV helper was moved to:

```text
archive/legacy_demo_scripts/src/database/bootstrap_legacy.py
```

It is a one-time migration/reference script and is not part of the current application runtime.
