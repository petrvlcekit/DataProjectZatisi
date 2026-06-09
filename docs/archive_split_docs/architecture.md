# Target Architecture

This document describes the intended architecture for the Zatisi Group customer analytics application.

The current project is a local Streamlit demo that reads manually supplied CSV exports. The near-term target is not a cloud ETL platform, but a local standalone analytical app with a local database and user-triggered batch imports.

A shared SQL Server or cloud database can be added later if the company wants centralized infrastructure. The architecture should make that future migration possible, but not require it now.

## Purpose

The application should help the marketing team:

- Monitor customer churn risk.
- Explore customer behavior and segments.
- Identify high-risk customers worth contacting.
- Understand why a customer belongs to a segment or risk group.
- Export campaign audiences or later send them to Mailkit.

The main data sources are:

- Apetee reservation data.
- POS/order data.
- Mailkit email send, response, and bounce data.
- Club membership and club segment data, currently inferred from available source data.

## Architecture Layers

```text
Source-system exports
  Apetee / POS / Mailkit CSV files
        |
        v
Streamlit batch import
        |
        v
Local raw import storage
        |
        v
Staging normalization
        |
        v
Core analytical model
        |
        v
Feature layer
        |
        v
ML scoring and business segmentation
        |
        v
Marketing mart
        |
        v
Streamlit marketing app
```

## Layer Responsibilities

### Batch Import

The user uploads new source-system exports through the app.

Target responsibility:

- Accept CSV files or ZIP archives.
- Detect source system and file type.
- Preview incoming data before commit.
- Run validation and duplicate checks.
- Ask the user to confirm import.

### Local Raw Import Storage

Stores source data exactly as received. In the current demo this is represented by CSV files in `data/raw`. In the local standalone app this should be represented by raw import tables in a local database, ideally DuckDB.

Target responsibility:

- Preserve original source records.
- Keep ingestion metadata.
- Avoid business transformations.
- Allow full reprocessing if transformation logic changes.

### Staging Normalization

Converts messy source-specific exports into typed, normalized source tables.

Current equivalent:

- `src/data_preparation/prepare_reservations.py`
- `src/data_preparation/prepare_orders.py`
- `src/data_preparation/prepare_mailkit.py`
- `src/data_preparation/prepare_mailkit_responses.py`
- `src/data_preparation/prepare_mailkit_bounce_responses.py`
- `src/data_preparation/prepare_campaign_details.py`

Target responsibility:

- Rename columns to internal naming conventions.
- Parse dates and numeric values.
- Trim text fields.
- Normalize customer IDs.
- Record invalid or unmapped rows.

### Core Analytical Model

Represents business entities independently of source-system quirks.

Target entities:

- Customers
- Restaurants
- Reservations
- Orders
- Order items
- Email sends
- Email events
- Campaigns
- Club memberships

Current equivalent:

- `data/processed/reservations_enriched.csv`
- `data/processed/customers_club_status.csv`

This layer is currently incomplete because most data still remains in source-shaped CSVs.

### Feature Layer

Builds customer-level features for analytics, ML training, ML scoring, and dashboarding.

Current equivalent:

- `src/modeling/create_customer_dataset.py`
- `data/processed/customer_model_dataset.csv`

Target responsibility:

- Aggregate customer reservation behavior.
- Aggregate customer spend and order behavior.
- Aggregate email engagement.
- Calculate recency, frequency, monetary, and behavioral signals.
- Support both historical training datasets and daily scoring datasets.

### ML Scoring And Business Segmentation

Produces churn risk and customer segments.

Current equivalent:

- `src/modeling/train_churn_model_club.py`
- `src/modeling/train_churn_model_nonclub.py`
- `src/modeling/score_customers_split_models.py`
- `src/modeling/create_customer_app_export.py`

Target responsibility:

- Train and version churn models.
- Score customers daily or on demand.
- Calculate risk segments.
- Calculate behavioral and campaign segments.
- Generate recommended actions and explanation reasons.

Business segmentation and campaign recommendations should eventually live outside the ML module because they are business rules, not model training logic.

### Marketing Mart

Provides the stable table consumed by the Streamlit app.

Current equivalent:

- `data/processed/customer_app_export.csv`

Target responsibility:

- One row per customer per scoring date.
- Include churn score, segment, recommendation, explanation, and display-ready fields.
- Hide messy source-system details from the UI.
- Be stable enough for saved filters and campaign exports.

### Streamlit Marketing App

The UI should be a thin layer over the marketing mart.

Current equivalent:

- `app/app.py`

Target responsibility:

- Load the current marketing mart.
- Provide filters and dashboards.
- Show customer detail and explanation.
- Export campaign audiences.
- Later integrate with Mailkit audience export or campaign workflow.

It should not perform raw data cleaning, feature engineering, or model scoring.

## Current State vs Target State

| Area | Current demo | Target design |
| --- | --- | --- |
| Storage | Local CSV files | Cloud database or local DuckDB simulation |
| Ingestion | Manual CSV placement | Scheduled source ingestion |
| Raw data | `data/raw` | Immutable raw tables/files with metadata |
| Transformations | Standalone scripts | Orchestrated pipeline stages |
| Checks | Manual console scripts | Structured validation gates |
| Core model | Partial | Explicit business entities |
| Features | Monolithic script | Feature modules/tables |
| ML | Local joblib models | Versioned model artifacts and metadata |
| App input | `customer_app_export.csv` | Marketing mart table/view |
| UI | Streamlit dashboard | Streamlit thin UI over stable mart |

## Recommended Local Architecture

The next clean iteration should keep the current CSV demo working while adding a local database-backed structure:

```text
data/
  raw/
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

Recommended local database:

```text
data/warehouse/zatisi_analytics.duckdb
```

DuckDB is a good local stand-in for a future analytical database because it supports SQL tables/views while remaining easy to run locally.

## Future Infrastructure Option

If the company later wants central infrastructure, the local database can be replaced by SQL Server or a cloud warehouse.

The important design principle is that the UI should depend on stable data contracts, not on the physical storage implementation.
