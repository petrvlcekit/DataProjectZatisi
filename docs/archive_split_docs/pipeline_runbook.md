# Pipeline Runbook

This document describes how the current demo pipeline works and how it should evolve toward a local standalone pipeline with batch imports and a local database.

## Current Local DuckDB Pipeline

The local standalone app now has a central refresh runner:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh
```

The same refresh can also be triggered from the Streamlit `Import dat` sidebar section after uploading and confirming source CSV files.

This runner does not run automatically when the Streamlit app starts.

Normal app startup:

```text
Streamlit UI
  -> reads latest persisted DuckDB tables
  -> displays current mart
```

Data refresh:

```text
user/admin action
  -> optional staging import
  -> core layer rebuild
  -> feature layer rebuild
  -> ML scoring refresh
  -> marketing mart rebuild
  -> validation report
```

The runner uses the existing trained model files and refreshes `ml_customer_churn_scores`.

It does not retrain ML models in the current phase.

### Current Refresh Steps

The default runner executes:

1. `build_core`
2. `build_customer_features`
3. `score_customers_from_features`
4. `build_marketing_mart`
5. `validate_refresh`

Current validation gates:

- `features_customer_current` row count matches `core_customers`.
- `mart_customer_marketing` row count matches `ml_customer_churn_scores`.
- Customer IDs are unique in feature and mart tables.
- `PRIVATE` / `LOCAL` customers are not marked as club in the mart.
- Churn probabilities are between 0 and 1.

### Current Verified Run

Latest verified local run:

```text
Status: PASSED
core_customers: 14,723
features_customer_current: 14,723
ml_customer_churn_scores: 14,723
mart_customer_marketing: 14,723
```

Current population rule:

- Customers are created only from Apetee reservations and Septim/POS visits.
- Mailkit is loaded as email activity/reference data, but Mailkit-only IDs do not enter the feature layer or marketing mart.

Reports are written to:

```text
data/artifacts/pipeline_runs/
```

### Refresh After Importing New CSV Files

The same runner can optionally import raw CSV files before rebuilding analytical layers:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh --import-file data\raw\new_file.csv --created-by marketing_user
```

Multiple files can be passed by repeating `--import-file`:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh `
  --import-file data\raw\apetee_export.csv `
  --import-file data\raw\pos_export.csv `
  --import-file data\raw\mailkit_export.csv `
  --created-by marketing_user
```

Duplicate file hashes are blocked by default.

For development/testing only, duplicate file import can be forced:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh --import-file data\raw\file.csv --force-import
```

## Legacy Manual CSV Pipeline

Before the DuckDB runner, the demo scripts were run manually in the correct order.

Legacy CSV order:

```powershell
.\.venv\Scripts\python.exe src\data_preparation\prepare_reservations.py
.\.venv\Scripts\python.exe src\data_preparation\prepare_orders.py
.\.venv\Scripts\python.exe src\data_preparation\prepare_mailkit.py
.\.venv\Scripts\python.exe src\data_preparation\prepare_mailkit_responses.py
.\.venv\Scripts\python.exe src\data_preparation\prepare_mailkit_bounce_responses.py
.\.venv\Scripts\python.exe src\data_preparation\prepare_campaign_details.py
.\.venv\Scripts\python.exe src\data_preparation\enrich_reservations_with_club.py
.\.venv\Scripts\python.exe src\modeling\create_customer_dataset.py
.\.venv\Scripts\python.exe src\modeling\train_churn_model_club.py
.\.venv\Scripts\python.exe src\modeling\train_churn_model_nonclub.py
.\.venv\Scripts\python.exe src\modeling\score_customers_split_models.py
.\.venv\Scripts\python.exe src\modeling\create_customer_app_export.py
.\.venv\Scripts\python.exe src\data_checks\check_customer_app_export.py
```

Start the app:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app\app.py
```

## Current Important Outputs

| Stage | Output |
| --- | --- |
| Reservations staging | `data/processed/reservations_unified.csv` |
| Orders staging | `data/processed/orders_unified.csv` |
| Mailkit staging | `data/processed/mailkit_unified.csv` |
| Mailkit responses staging | `data/processed/mailkit_responses_unified.csv` |
| Mailkit bounces staging | `data/processed/mailkit_bounce_responses_unified.csv` |
| Campaign details staging | `data/processed/campaign_details_unified.csv` |
| Core customer club lookup | `data/processed/customers_club_status.csv` |
| Core enriched reservations | `data/processed/reservations_enriched.csv` |
| Customer feature/training dataset | `data/processed/customer_model_dataset.csv` |
| Scored customers | `data/processed/customer_churn_scores_split.csv` |
| Marketing mart | `data/processed/customer_app_export.csv` |

## Target Local Standalone Pipeline

The next iteration should expose the existing local runner through the Streamlit UI.

Developer/manual runner:

```text
src/pipelines/run_local_refresh.py
```

Future Streamlit import workflow:

```text
src/imports/*
src/pipelines/run_after_import_refresh.py
```

Full-refresh target behavior:

1. Optionally load raw files.
2. Build staging tables for imported files.
3. Validate staging tables.
4. Build core analytical tables.
5. Build customer feature tables.
6. Score customers with the existing trained model files.
7. Build marketing mart.
8. Validate marketing mart.
9. Write a pipeline report.

The runner should produce a clear result:

```text
PASS / WARN / FAIL
```

Batch-import target behavior:

1. User uploads new files in Streamlit.
2. App creates an `import_batch`.
3. App parses uploaded files into a temporary area.
4. App validates schema, types, and business rules.
5. App detects duplicate files and duplicate rows.
6. App matches source customer IDs to internal customers.
7. App shows import preview and report.
8. User confirms import.
9. App commits accepted rows to the local database.
10. App refreshes staging/core/features/mart tables.
11. App shows final import result.

Current safe preview command:

```powershell
.\.venv\Scripts\python.exe -m src.imports.preview_file data\raw\objednavky.csv
```

This validates a CSV file and detects its source schema without committing rows to the database.

## Future Production-Like Schedule

If the company later wants automation, the pipeline could run daily:

```text
Daily ingest
  -> Raw storage update
  -> Staging refresh
  -> Core refresh
  -> Feature refresh
  -> Customer scoring
  -> Marketing mart refresh
  -> Streamlit reads latest mart
```

Model retraining should not necessarily happen daily. A reasonable approach:

- Score daily.
- Retrain weekly, monthly, or after enough new data accumulates.
- Always store model version and score date.

## Migration Path

Step 1:

- Keep current CSV files.
- Add documentation and data contracts.
- Add one pipeline runner for local refresh.

Step 2:

- Refactor current scripts into callable functions.
- Keep CLI entry points for manual use.

Step 3:

- Add a local database, preferably DuckDB.
- Create import metadata, staging, core, features, and mart tables.

Step 4:

- Add Streamlit batch import page.
- Implement preview, validation, deduplication, and import commit.

Step 5:

- Split training feature creation from scoring feature creation.

Step 6:

- Add model metadata and scoring metadata.

Step 7:

- Replace local CSV/DuckDB source with cloud database tables when available.
