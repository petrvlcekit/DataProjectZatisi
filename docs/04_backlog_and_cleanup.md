# Backlog And Cleanup

This document tracks what still needs to be decided, improved, or cleaned up.

## Current Shareable State

The app is ready to share with the team as a data-layer baseline:

- DuckDB database exists and refreshes successfully
- imports support current source CSV structures
- core/features/scores/mart rebuild in one pipeline
- Streamlit reads from the mart
- Mailkit-only contacts no longer inflate customer counts
- UI filters are usable for exploration
- legacy CSV preparation/check scripts were moved outside the main runtime path

The main remaining work is ML redesign, business rule confirmation, and UI polishing.

## Business Decisions To Confirm

### Apetee

- Which statuses represent a valid reservation/activity?
- What exactly happens when a reservation is cancelled?
- Should waiting-list rows count anywhere?
- How should empty/unknown status be handled?
- Should `Guests = 0` be excluded, fixed, or flagged?
- What threshold defines group/corporate/event reservations?

### SEPTIM/POS

- Which segments should be excluded from marketing analytics?
- Which segments are club levels, private/local, corporate, voucher, event, or unknown?
- Confirm `SourceKey` / `CenterKey` restaurant mapping.
- Confirm `DinnerLunchKey` lunch/dinner mapping.
- Confirm what `NumberOfCovers` means.
- Decide how to handle very high spend outliers.

### Mailkit

- Confirm unsubscribe/spam/bounce event semantics.
- Decide whether soft bounce should block marketing or only warn.
- Decide attribution window between email campaign and restaurant visit.
- Confirm which response types count as human engagement.

## Technical Improvements

### Non-Technical Launch

Recommended delivery improvement for Windows users:

```text
setup_windows.bat
run_windows.bat
```

Expected behavior:

- setup creates `.venv`
- setup installs `requirements.txt`
- run starts the Streamlit app through the local virtual environment
- the user works only with a browser window opened on localhost

These launch scripts are planned but not implemented yet.

### Import Layer

Recommended next improvements:

- add batch rollback/delete function
- store rejected rows in `import_rejected_rows`
- add business-key deduplication for overlapping monthly files
- distinguish hard-block validation errors from warning-only issues
- add configurable source column mapping in UI
- improve import report for non-technical users

### Data Model

Recommended additions:

```text
customer_activity_events
features_customer_monthly
training_customer_churn_monthly
```

Purpose:

- support final ML training
- preserve historical snapshots
- model return/churn with correct time logic

### UI

Recommended improvements:

- keep import and analytics visually separated
- improve Customer 360 detail view
- add clearer metric descriptions/tooltips
- add better export explanations
- add business-friendly data quality panel

## Files And Folders That Are Probably Legacy

These should not be deleted blindly, but they are no longer the clean main path of the app.

| Path | Current Meaning | Recommendation |
| --- | --- | --- |
| `archive/legacy_demo_scripts/src/data_preparation/` | Old/manual CSV preparation scripts from demo phase | Already archived outside main runtime path |
| `archive/legacy_demo_scripts/src/data_checks/` | Ad hoc inspection/check scripts | Already archived; convert useful checks into pipeline validation if needed |
| `data/processed/` | Old CSV outputs used by the original demo | Keep as historical reference until app no longer depends on them |
| `data/interim/` | Temporary/generated intermediate files | Can be cleaned once generation is understood |
| `reports/outputs/` | Old/manual analysis outputs | Archive or regenerate from DuckDB as needed |
| `notebooks/` | Exploratory work | Keep outside production path |
| `src/modeling/create_customer_app_export.py` | Old CSV export generation path | Likely legacy after mart adoption |
| `src/modeling/create_customer_dataset.py` | Old dataset creation path | Revisit during ML redesign |
| `src/modeling/score_customers.py` | Old single-model CSV scoring path | Legacy/reference only |
| `src/modeling/score_customers_split_models.py` | Old split-model CSV scoring path | Legacy/reference only |
| `src/modeling/train_churn_model*.py` | Existing/demo training scripts | Legacy/reference only until ML redesign |
| `archive/legacy_demo_scripts/src/database/bootstrap_legacy.py` | Old helper that bootstrapped DuckDB from processed CSV outputs | Archived one-time migration/reference script |
| `docs/archive_split_docs/` | Older detailed documents | Historical reference only |

## Suggested Future Cleanup Sequence

1. Keep the current compact docs as source of truth.
2. Run the app and refresh pipeline from DuckDB only.
3. Check whether any code still reads `data/processed/*.csv`.
4. If not, move old processed CSVs to an archive folder.
5. Replace useful archived data check scripts with proper validation functions.
6. Remove archived demo scripts only after final ML redesign no longer needs them as reference.
7. Redesign ML training using historical feature snapshots.

## Do Not Clean Yet

Do not remove these until after ML redesign:

- old model files in `models/`
- old modeling scripts
- old processed CSVs

Reason:

The current scoring adapter and comparison/debugging may still need them during the transition.

The only active scoring script in the current refresh pipeline is:

```text
src/modeling/score_customers_from_features.py
```
