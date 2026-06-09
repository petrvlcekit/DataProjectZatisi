# Data Flow

This document maps the current demo pipeline to the intended target architecture.

The near-term target is a local standalone app with user-triggered batch imports and a local analytical database. The current demo still uses CSV files and manual script execution.

## Current Demo Flow

```text
data/raw/*.csv
  |
  v
src/data_preparation/*.py
  |
  v
data/processed/*_unified.csv
  |
  v
src/data_preparation/enrich_reservations_with_club.py
  |
  v
data/processed/reservations_enriched.csv
data/processed/customers_club_status.csv
  |
  v
src/modeling/create_customer_dataset.py
  |
  v
data/processed/customer_model_dataset.csv
  |
  v
src/modeling/train_churn_model_club.py
src/modeling/train_churn_model_nonclub.py
  |
  v
models/*.joblib
  |
  v
src/modeling/score_customers_split_models.py
  |
  v
data/processed/customer_churn_scores_split.csv
  |
  v
src/modeling/create_customer_app_export.py
  |
  v
data/processed/customer_app_export.csv
  |
  v
app/app.py
```

## Target Local Standalone Flow

```text
User uploads monthly CSV exports
  |
  v
Streamlit Data Import page
  |
  v
Temporary import preview
  |
  v
Validation, duplicate detection, customer matching preview
  |
  v
User confirms import
  |
  v
Local DuckDB raw import tables
  |
  v
Staging tables
  |
  v
Core analytical tables
  |
  v
Feature tables
  |
  v
ML scores and business segmentation
  |
  v
Marketing mart
  |
  v
Streamlit marketing UI
```

## Source To Staging

### Reservations

Raw files:

- `rezervace.csv`
- `rezervace_2.csv`
- `rezervace_3.csv`
- `rezervace_4.csv`
- `rezervace_5.csv`

Current script:

- `src/data_preparation/prepare_reservations.py`

Output:

- `data/processed/reservations_unified.csv`

Purpose:

- Convert several reservation export formats into one normalized reservation table.

### Orders

Raw files:

- `objednavky_2.csv`

Current development decision:

- `objednavky.csv` is redundant for the current build.
- `objednavky.csv` covers 2025-01-02 to 2026-04-14.
- `objednavky_2.csv` covers 2024-01-01 to 2026-03-31 and is already cleaned from zero-price menu/component rows.
- Use `objednavky_2.csv` as the POS historical source for the current analytical database.

Current script:

- `src/data_preparation/prepare_orders.py`

Output:

- `data/processed/orders_unified.csv`

Purpose:

- Normalize POS/order lines into one order-item-like table.

### Mailkit Sends

Raw files:

- `mailkit.csv`
- `mailkit_2.csv`

Current script:

- `src/data_preparation/prepare_mailkit.py`

Output:

- `data/processed/mailkit_unified.csv`

Purpose:

- Normalize email send records and customer IDs.

### Mailkit Responses

Raw files:

- `mailkit_responses.csv`
- `mailkit_responses_2.csv`

Current script:

- `src/data_preparation/prepare_mailkit_responses.py`

Output:

- `data/processed/mailkit_responses_unified.csv`

Purpose:

- Normalize email response events.
- Fill missing customer IDs from `mailkit_unified.csv` by `ID_send`.
- Drop rows that cannot be linked to a customer.

### Mailkit Bounces

Raw files:

- `mailkit_bounce_responses.csv`
- `mailkit_bounce_responses_2.csv`

Current script:

- `src/data_preparation/prepare_mailkit_bounce_responses.py`

Output:

- `data/processed/mailkit_bounce_responses_unified.csv`

Purpose:

- Normalize email bounce records.
- Fill missing customer IDs from `mailkit_unified.csv`.
- Drop rows that cannot be linked to a customer.

### Campaign Details

Raw files:

- `campaign_details.csv`
- `campaign_details_2.csv`

Current script:

- `src/data_preparation/prepare_campaign_details.py`

Output:

- `data/processed/campaign_details_unified.csv`

Purpose:

- Normalize campaign-level metrics.

Current note:

- This output is prepared and checked, but it is not yet used by the main churn feature pipeline.

## Staging To Core

Current script:

- `src/data_preparation/enrich_reservations_with_club.py`

Inputs:

- `reservations_unified.csv`
- `orders_unified.csv`

Outputs:

- `reservations_enriched.csv`
- `customers_club_status.csv`

Purpose:

- Infer customer club status and segment from reservation and order fields.
- Add club status and final segment to reservations.

Important current limitation:

- Club membership is inferred, not loaded from a dedicated club membership source of truth.

## Core To Features

Current script:

- `src/modeling/create_customer_dataset.py`

Inputs:

- `reservations_enriched.csv`
- `orders_unified.csv`
- `mailkit_unified.csv`
- `mailkit_responses_unified.csv`
- `mailkit_bounce_responses_unified.csv`

Output:

- `customer_model_dataset.csv`

Purpose:

- Build one customer-level feature table.
- Create historical ML target using a fixed cutoff date.

Current target settings:

- `CUTOFF_DATE = 2025-10-01`
- `PREDICTION_WINDOW_DAYS = 180`

Important target limitation:

- This output mixes features and training target. Daily production scoring should use a feature table without future target columns.

## Features To Scores

Current scripts:

- `src/modeling/train_churn_model_club.py`
- `src/modeling/train_churn_model_nonclub.py`
- `src/modeling/score_customers_split_models.py`

Inputs:

- `customer_model_dataset.csv`
- `models/churn_model_club_random_forest.joblib`
- `models/churn_model_nonclub_random_forest.joblib`

Output:

- `customer_churn_scores_split.csv`

Purpose:

- Score club customers with the club model.
- Score non-club customers with the non-club model.
- Add churn risk, return probability, risk segment, and model name.

## Scores To Marketing Mart

Current script:

- `src/modeling/create_customer_app_export.py`

Input:

- `customer_churn_scores_split.csv`

Output:

- `customer_app_export.csv`

Purpose:

- Add campaign segment, subsegment, campaign topic, contact priority, email angle, recommended action, and personalization reason.
- Sort customers by contact priority and churn risk.

## Marketing Mart To UI

Current app:

- `app/app.py`

Input:

- `customer_app_export.csv`

Purpose:

- Provide dashboards, filters, customer detail, and campaign audience export.
