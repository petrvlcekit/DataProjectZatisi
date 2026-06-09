# System Overview

The application is a local standalone customer analytics system for the Zatisi Group marketing team.

It is designed for the current business reality:

- no cloud data platform is required now
- users can run the app locally on Windows
- analysts can import monthly CSV exports from source systems
- the app stores a persistent local analytical database in DuckDB
- marketing users work in a Streamlit interface

The architecture can later be moved to SQL Server or a cloud warehouse, but the current target is a clean local analytical app.

## Architecture

```text
Source systems
  Apetee        reservations
  SEPTIM/POS    visits, bills, order items, spend
  Mailkit       sends, responses, bounces, campaign metadata
        |
        v
Monthly CSV exports
        |
        v
Import module
  file detection
  schema validation
  preview
  period overlap warnings
  duplicate file hash detection
        |
        v
DuckDB warehouse
  import metadata
  staging
  core
  features
  ML scores
  marketing mart
        |
        v
Streamlit UI
  import workflow
  dashboards
  churn/risk explorer
  segmentation
  customer detail
  export
```

## Runtime Flow

Normal user flow:

1. User starts the Streamlit app.
2. The app reads the existing DuckDB database.
3. Analytics are immediately available from the last successful refresh.
4. If the user imports a new monthly batch, the app validates the CSV files.
5. After confirmation, accepted rows are written into staging tables.
6. The local refresh pipeline rebuilds core, features, scores, and mart.
7. The UI shows the updated marketing mart.

The app should not depend on raw CSV files during normal analytics usage. Raw CSVs are inputs to import, not the analytical source of truth.

## Main Code Areas

| Path | Role |
| --- | --- |
| `app/` | Streamlit UI and UI data access |
| `src/database/` | DuckDB connection, schema, initialization |
| `src/imports/` | File detection, preview, validation, import metadata, staging import |
| `src/pipelines/` | End-to-end local refresh pipeline |
| `src/transformations/staging/` | Source-specific raw-to-staging normalization |
| `src/transformations/core/` | Clean analytical business entities |
| `src/transformations/features/` | Customer-level feature snapshot |
| `src/transformations/marts/` | Final marketing mart for Streamlit |
| `src/modeling/` | Current demo scoring and legacy model compatibility |

## Tech Stack

| Technology | Use |
| --- | --- |
| Python | Main application and data processing language |
| Streamlit | Local user interface |
| DuckDB | Local analytical database |
| pandas | CSV parsing and transformations |
| joblib / scikit-learn-style models | Current demo model loading/scoring |

## Current Readiness

The data layer is currently a good shared baseline:

- imports can load supported source CSV files into staging
- analytical layers rebuild successfully
- customer population is controlled by Apetee and SEPTIM/POS only
- Mailkit enriches email behavior but does not create customers
- Streamlit reads the marketing mart instead of raw CSVs

The ML layer is intentionally transitional. It will be redesigned after the data layer is accepted.

## Design Principles

- Keep source data, analytical data, ML output, and UI output separate.
- Keep raw/source quirks in import and staging, not in the UI.
- Use DuckDB as the local warehouse, not just as a temporary file cache.
- Make every customer-facing metric traceable back to source tables.
- Treat import warnings and open business decisions explicitly.
