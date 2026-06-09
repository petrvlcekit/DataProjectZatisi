# Database And Data Lineage

The local analytical database is:

```text
data/warehouse/zatisi_analytics.duckdb
```

The physical schema is defined in:

```text
src/database/schema.py
```

## Warehouse Layers

```text
DuckDB
  |
  +-- Import metadata
  |
  +-- Staging layer
  |
  +-- Core analytical layer
  |
  +-- Feature layer
  |
  +-- ML scoring output
  |
  +-- Marketing mart
```

## Layer Responsibilities

| Layer | Purpose | Main Tables |
| --- | --- | --- |
| Import metadata | Audit what was imported, when, from which file, with which warnings/errors | `import_batches`, `import_files`, `import_validation_results`, `import_rejected_rows` |
| Staging | Normalize source columns and types while staying close to raw systems | `stg_reservations`, `stg_orders`, `stg_mailkit_sends`, `stg_mailkit_responses`, `stg_mailkit_bounces`, `stg_campaign_details` |
| Core | Clean business entities independent of source CSV quirks | `core_customers`, `core_reservations`, `core_orders`, `core_order_items`, `core_campaigns`, `core_email_sends`, `core_email_responses`, `core_email_bounces` |
| Features | One current customer-level analytical snapshot | `features_customer_current` |
| ML scores | Current churn/risk scoring output | `ml_customer_churn_scores` |
| Marketing mart | Final UI/export customer table | `mart_customer_marketing` |

## High-Level Data Model

```mermaid
erDiagram
    import_batches ||--o{ import_files : contains
    import_batches ||--o{ import_validation_results : has

    import_batches ||--o{ stg_reservations : loads
    import_batches ||--o{ stg_orders : loads
    import_batches ||--o{ stg_mailkit_sends : loads
    import_batches ||--o{ stg_mailkit_responses : loads
    import_batches ||--o{ stg_mailkit_bounces : loads

    core_customers ||--o{ core_reservations : has
    core_customers ||--o{ core_orders : has
    core_orders ||--o{ core_order_items : contains
    core_customers ||--o{ core_email_sends : receives
    core_customers ||--o{ core_email_responses : triggers
    core_customers ||--o{ core_email_bounces : has

    core_customers ||--|| features_customer_current : aggregates_to
    features_customer_current ||--|| ml_customer_churn_scores : scores
    features_customer_current ||--|| mart_customer_marketing : feeds
    ml_customer_churn_scores ||--|| mart_customer_marketing : enriches
```

Relationships are mostly logical, not enforced by DuckDB foreign keys.

## Customer Population Rule

Current production-like rule:

```text
core_customers = customers seen in Apetee reservations or SEPTIM/POS visits
```

Mailkit is not a source of customer population. It is only used for email engagement and email suppression features.

This prevents the mart from being inflated by many Mailkit-only contacts that have no restaurant activity in the analytical scope.

## Source To Staging Lineage

### Apetee Reservations

```text
raw Apetee CSV
  -> src/imports/file_detection.py
  -> src/transformations/staging/reservations.py
  -> stg_reservations
```

Main normalized fields:

| Source meaning | Staging field |
| --- | --- |
| customer ID | `id_zakaznika` |
| restaurant | `restaurant` |
| reservation date | `datum` |
| reservation time | `cas` |
| guests | `pocet_osob` |
| status | `status` |
| table | `stul` |
| segment | `segment` |

### SEPTIM/POS Visits And Items

```text
raw SEPTIM/POS CSV
  -> src/imports/file_detection.py
  -> src/transformations/staging/orders.py
  -> stg_orders
```

One raw row is one POS item line. A visit is later derived from customer/date/record/source information.

Main normalized fields:

| Source meaning | Staging field |
| --- | --- |
| customer ID | `id_zakaznika` |
| record/account number | `ucet` |
| restaurant/source key | `source_key` |
| item description | `polozka` |
| date | `datum` |
| segment | `segment` |
| amount with VAT | `utrata` |
| lunch/dinner key | `obed_vecere` |
| covers | `number_of_covers` |

Restaurant mapping currently assumed:

| Source key | Restaurant |
| --- | --- |
| `121`, `1211` | V Zátiší |
| `123`, `1231` | Mlýnec |

Lunch/dinner mapping currently assumed:

| DinnerLunchKey | Meaning |
| --- | --- |
| `0` | lunch |
| `1` | dinner |

### Mailkit

```text
raw Mailkit CSVs
  -> src/imports/file_detection.py
  -> src/transformations/staging/mailkit.py
  -> stg_mailkit_sends / stg_mailkit_responses / stg_mailkit_bounces / stg_campaign_details
```

Mailkit contributes:

- email send counts
- last email date
- open/read/click engagement
- bot read/click exclusion
- bounce/spam/unsubscribe suppression signals
- campaign metadata

Mailkit-only customers do not enter `core_customers`.

## Staging To Core Lineage

Implemented in:

```text
src/transformations/core/build_core.py
```

Core tables:

| Table | Meaning |
| --- | --- |
| `core_customers` | Customer master for analytical app |
| `core_reservations` | Clean reservation records from Apetee |
| `core_orders` | POS visits/accounts aggregated from item rows |
| `core_order_items` | POS ordered items |
| `core_campaigns` | Email campaign metadata |
| `core_email_sends` | Email sends |
| `core_email_responses` | Human/bot response events |
| `core_email_bounces` | Bounce/spam/unsubscribe style events |

Current important caveat:

```text
Reservations and POS visits are not forcibly joined into a single visit table.
They remain separate facts and are connected analytically by customer/date when needed.
```

This is intentional because a customer can visit without a reservation, reserve without POS evidence, or have multiple POS records on the same date.

## Core To Features

Implemented in:

```text
src/transformations/features/build_customer_features.py
```

Current table:

```text
features_customer_current
```

This is one current row per customer. It includes:

- customer segment and club flags
- reservation recency/frequency
- POS visit recency/frequency
- spend metrics
- preferred restaurant/time
- item-category preferences
- email engagement
- email suppression signals

Important limitation:

```text
features_customer_current is a current snapshot, not a historical ML training table.
```

Final ML should add monthly/daily historical feature snapshots.

## Features And Scores To Mart

Implemented in:

```text
src/modeling/score_customers_from_features.py
src/transformations/marts/build_marketing_mart.py
```

Final UI table:

```text
mart_customer_marketing
```

The mart is the Streamlit contract. It combines:

- customer features
- current churn/risk scores
- risk segment
- priority
- recommended action
- explanation fields
- export-ready columns

## Current Verified Counts

```text
core_customers:             14,723
features_customer_current:  14,723
ml_customer_churn_scores:   14,723
mart_customer_marketing:    14,723
```

These counts should match after a successful refresh.
