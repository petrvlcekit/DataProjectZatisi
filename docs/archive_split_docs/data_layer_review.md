# Data Layer Review

This document summarizes the current readiness of the database, import module, and data preparation flow.

It is meant as a handoff document before deeper ML redesign work starts.

## Current Status

The local data layer is functional and can be shared with the team for continued UI and ML iteration.

Current verified core counts:

```text
core_customers: 14,723
features_customer_current: 14,723
ml_customer_churn_scores: 14,723
mart_customer_marketing: 14,723
```

Current customer population rule:

```text
A customer enters analytics only through Apetee reservations or SEPTIM/POS visits.
Mailkit is loaded as email activity/reference data only.
Mailkit-only IDs do not create customers or mart rows.
```

## What Works Well

- DuckDB is used as a persistent local analytical warehouse.
- Source data is separated from analytical output through clear layers:

```text
import metadata
  -> staging
  -> core
  -> features
  -> ML scores
  -> marketing mart
  -> Streamlit UI
```

- Streamlit reads the marketing mart instead of raw CSV files.
- Import has file type detection, required-column checks, duplicate file hash detection, period overlap warnings, and validation warnings.
- Staging transforms normalize source columns into internal names.
- Core tables represent stable business entities:
  - customers
  - reservations
  - POS visits/orders
  - POS items
  - email sends/responses/bounces
  - campaigns
- Feature and mart row counts match the current customer master.
- `private` and `local` are treated as non-club local/prospect categories.
- Mailkit bot events are not counted as human click/read engagement.
- Email suppression fields exist in the mart:
  - `email_marketing_allowed`
  - `email_suppression_reason`

## Current Import Behavior

The import flow is currently:

```text
CSV upload/path
  -> schema detection and preview
  -> warnings/errors
  -> optional user confirmation
  -> append accepted rows into stg_* table
  -> rebuild core/features/scoring/mart
  -> write pipeline report
```

Important implementation detail:

```text
Import is append-to-staging plus full analytical rebuild.
It is not yet a transactional production ingestion system with rollback and rejected-row quarantine.
```

This is acceptable for the current local standalone app, but should be clearly understood.

## Known Limitations

### Import And Batch Management

- Period overlap is a warning, not a hard block.
- Exact duplicate file hashes are blocked unless force import is enabled.
- Row-level deduplication relies on staging primary keys/row hashes, but row hashes include `source_row_number`, so overlapping monthly extracts with shifted row numbers may still create duplicate business events.
- `import_rejected_rows` exists in the schema but is not fully used yet.
- Import metadata can say a file was imported even if future improvements add partial rejection; currently imports are mostly all-or-error.
- There is no explicit rollback UI for a bad batch.

Recommended next improvements:

- add a batch rollback/delete function
- add row-level rejected row capture
- define hard-block rules versus warning-only rules
- add business-key deduplication for reservations and POS visits

### Raw Source Quality

Open decisions:

- Which Apetee statuses are valid visits/reservations?
- Does Apetee create a new row when a reservation is cancelled, or mutate an existing row?
- Should rows with empty/unknown status be accepted as analytical reservations?
- How should `party_size = 0` be handled?
- Should party size >= 20 be excluded, flagged, or kept?
- Which SEPTIM/POS customer segments are corporate/event/voucher and should be excluded from marketing analytics?
- What exactly does `NumberOfCovers` mean?
- Are POS high-spend outliers normal business events, group events, or source artifacts?

### Current Feature Layer

`features_customer_current` is a current snapshot, not a training dataset.

It is good for:

- Streamlit dashboard
- current customer segmentation
- current scoring refresh
- export

It is not enough for final ML training because it does not contain historical snapshots.

Needed for ML redesign:

```text
customer_activity_events
features_customer_monthly
training_customer_churn_monthly
```

### Current ML Layer

Current scoring reuses existing demo model files:

```text
models/churn_model_club_random_forest.joblib
models/churn_model_nonclub_random_forest.joblib
```

The scoring adapter maps `features_customer_current` into the legacy model input shape.

This is useful for a working demo refresh, but it is not final ML:

- models were not trained on the new DuckDB feature layer
- there is no historical training snapshot table yet
- target is not yet redesigned around valid reservation/POS activity
- probabilities are not calibrated for production interpretation

## Data Observations Useful For ML

Current population:

```text
club:     3,897
nonclub: 10,826
```

Source coverage:

```text
club:
  valid reservation: 2,587
  POS visit:         2,959
  both:              1,822
  POS only:          1,137
  reservation only:    765

nonclub:
  valid reservation: 9,559
  POS visit:           223
```

Conclusion:

```text
Club modeling should use both reservations and POS.
POS is not just a replacement for reservations; the two sources overlap only partially.
Nonclub modeling should rely mostly on reservations and treat POS as an exceptional/optional signal.
```

For future ML, create a unified activity event layer:

```text
valid reservation OR POS visit = customer activity
```

Then keep separate features:

- reservation-only frequency/recency
- POS-only frequency/recency/spend
- unified activity frequency/recency

## Recommended Data Layer Next Steps

Before final ML training:

1. Finalize Apetee status mapping.
2. Define group/corporate/event exclusion or flagging rules.
3. Confirm `NumberOfCovers`.
4. Add `customer_activity_events`.
5. Add historical monthly features.
6. Define ML labels:

```text
returned_next_180d
returned_next_365d
days_to_next_activity
```

7. Decide separate business interpretation:

```text
club = churn risk
nonclub = return/conversion propensity
```

## Sharing Readiness

The app is ready to share with classmates/team as a clean local analytical baseline, with these caveats:

- ML scoring is still demo/transitional.
- Import is controlled local batch import, not production ETL.
- Some business data-quality rules still require marketing/operations confirmation.
- Documentation should treat `system_overview.md`, `database_model.md`, `data_lineage.md`, and this document as the current source of truth.

