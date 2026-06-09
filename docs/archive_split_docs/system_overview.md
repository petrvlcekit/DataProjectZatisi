# System Overview

This is the main conceptual overview of the Zatisi local analytical app.

The app should be understood as one local analytical system:

```text
source exports
  -> controlled local import
  -> DuckDB analytical warehouse
  -> churn scoring and business segmentation
  -> marketing mart
  -> Streamlit analytics UI
```

## What The System Is

The system is a local standalone customer analytics application for the Zatisi Group marketing team.

It is not meant to be a cloud data platform in the near term. It should run locally, keep a persistent local DuckDB database, and let a user manually load new monthly source exports.

The same architecture can later be moved to SQL Server or a cloud warehouse if the company wants centralized infrastructure.

## Current Readiness

The data layer is currently usable as the app baseline:

- source CSV files can be imported into staging
- analytical layers can be rebuilt locally
- the marketing mart has one row per restaurant-relevant customer
- Streamlit reads from DuckDB and supports analytics, filters, import, and export

The ML layer is intentionally transitional:

- existing demo model files are reused
- scoring refreshes after data refresh
- model training is not part of the refresh pipeline yet
- final ML redesign should use historical feature snapshots and a cleaner return/churn target

## Main Components

| Component | Role |
| --- | --- |
| Source exports | CSV files from Apetee, SEPTIM POS, and Mailkit |
| Streamlit import UI | Lets a user upload and validate new data batches |
| Local pipeline | Loads data, rebuilds analytical layers, scores customers, rebuilds the mart |
| DuckDB warehouse | Persistent local analytical database with clear data layers |
| ML scoring | Uses customer features to calculate churn risk |
| Business segmentation | Converts analytical attributes into marketing-friendly groups and actions |
| Marketing mart | Final customer table used by the app |
| Streamlit analytics UI | Dashboards, churn explorer, segmentation, Customer 360, and export |

## DuckDB Is The Center

DuckDB is the local analytical database.

It should be treated like a small local data warehouse, with layers:

```text
import metadata
  -> staging
  -> core / clean analytical layer
  -> feature layer
  -> ML scores
  -> marketing mart
```

The Streamlit UI should not depend directly on raw CSV files. It should read from the marketing mart.

## Layer Definitions

### Import Metadata

Stores audit information about loaded files:

- file name
- file hash
- source system
- detected file type
- row count
- import time
- validation warnings/errors
- imported period range

This layer answers: what did we load, when, and with what quality?

### Staging Layer

Staging tables are source-normalized but still close to the source systems.

They do:

- rename columns into internal names
- parse dates
- parse numbers
- preserve source rows
- attach import metadata

They should not do heavy business logic.

Examples:

- `stg_reservations`
- `stg_orders`
- `stg_mailkit_sends`
- `stg_mailkit_responses`
- `stg_mailkit_bounces`
- `stg_campaign_details`

### Core / Clean Analytical Layer

Core tables represent business entities independently of source CSV quirks.

This is the clean analytical layer and is close to an OLAP model, although it is not yet a fully formal star schema.

Examples:

- `core_customers`
- `core_reservations`
- `core_orders`
- `core_order_items`
- `core_email_sends`
- `core_email_responses`
- `core_email_bounces`
- `core_campaigns`

Future refinement could rename/restructure this layer into more warehouse-style tables such as `dim_customer`, `fact_order`, `fact_reservation`, and `fact_email_event`.

### Feature Layer

The feature layer aggregates behavior to customer level.

It answers questions such as:

- When did the customer last visit?
- How often does the customer visit?
- How much does the customer spend?
- Which restaurant does the customer prefer?
- Does the customer read/click emails?
- Is the customer a club member or local prospect?

Current main table:

- `features_customer_current`

### ML Scoring

ML scoring takes customer features and produces churn-risk predictions.

Current implementation:

- uses existing joblib churn models
- adapts the new feature layer into the shape expected by the old models
- writes scores into `ml_customer_churn_scores`

Future implementation should add proper model versioning, retraining, evaluation, and scoring history.

### Business Segmentation

Business segmentation is separate from ML.

ML answers:

```text
How risky is this customer?
```

Business segmentation answers:

```text
What should marketing do with this customer?
```

Examples:

- club vs non-club
- local prospect
- high-risk valuable customer
- email engaged customer
- recent inactive customer
- recommended campaign theme

Some of this currently happens while building the marketing mart. In the future, it should become a clearer standalone rules module.

### Marketing Mart

The marketing mart is the final UI-facing customer table.

It should have one row per customer and include:

- customer ID
- churn risk
- churn segment
- customer segment
- preferred restaurant/time
- reservation/order/email metrics
- recommended action
- explanation reason
- export-ready fields

Current main table:

- `mart_customer_marketing`

## What Streamlit Should Do

Streamlit has two roles:

1. Import interface
2. Analytics interface

As an import interface, it should:

- accept uploaded CSV files
- show preview and validation results
- show overlap/duplicate warnings
- ask for confirmation
- run the pipeline

As an analytics interface, it should:

- read `mart_customer_marketing`
- show dashboards and filters
- show customer detail
- export selected audiences

It should not contain raw transformation logic.

## What Keeps The App Clean

The app stays maintainable if each layer has one responsibility:

```text
CSV/source mess stays in staging.
Business entities live in core.
Customer aggregates live in features.
Predictions live in ML scores.
Marketing-facing output lives in the mart.
Streamlit only displays and triggers workflows.
```

If a new feature is added, first decide which layer owns it. That prevents the app from becoming a mix of UI code, data cleaning, and model logic.
