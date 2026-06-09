# Zatisi Customer Analytics App

Local Streamlit + DuckDB customer analytics application for Zatisi Group.

The app supports:

- local batch import of CSV exports from Apetee, SEPTIM/POS, and Mailkit
- persistent local DuckDB analytical warehouse
- customer-level features
- current demo churn scoring
- marketing-facing dashboard, filters, Customer 360, and export

## Current Architecture

```text
source CSV exports
  -> import metadata and staging
  -> core analytical entities
  -> customer feature snapshot
  -> ML scoring output
  -> marketing mart
  -> Streamlit app
```

The Streamlit app reads primarily from:

```text
mart_customer_marketing
```

in:

```text
data/warehouse/zatisi_analytics.duckdb
```

## Setup

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run The App

```powershell
.\.venv\Scripts\streamlit.exe run app\app.py
```

or:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app\app.py
```

## Planned Non-Technical Windows Launch

For a non-technical client delivery, the project should include simple Windows helper scripts:

```text
setup_windows.bat
run_windows.bat
```

Planned behavior:

- `setup_windows.bat` creates a local `.venv` and installs `requirements.txt`
- `run_windows.bat` starts Streamlit from that virtual environment
- the user should not need to type Python commands manually

These scripts are not included yet because the current phase is still focused on technical validation and ML/model refinement.

## Refresh The Local Analytical Database

Run a full rebuild of core, features, scoring, mart, and validation:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh
```

Import one or more source CSVs before refresh:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh --import-file data\raw\some_export.csv
```

## Current Important Caveat

The data layer is the current focus and is mostly ready for team review.

The ML layer currently uses trained model files through a compatibility adapter:

```text
current features -> compatibility adapter -> existing demo model files -> churn scores
```

The active scoring script is:

```text
src/modeling/score_customers_from_features.py
```

Other modeling scripts in `src/modeling/` are legacy/reference scripts from the original CSV-based workflow. Model training can be redesigned later using historical feature snapshots and a cleaner churn/return target.

## Documentation

Start with:

- `docs/README.md`
- `docs/00_system_overview.md`
- `docs/01_database_and_lineage.md`
- `docs/02_imports_and_source_contracts.md`
- `docs/03_ml_and_scoring.md`
- `docs/04_backlog_and_cleanup.md`
- `docs/technical_report.html`

## Current Customer Population Rule

Customers enter analytics only through:

- Apetee reservations
- SEPTIM/POS visits

Mailkit is loaded as email activity/reference data, but Mailkit-only IDs do not create customers or marketing mart rows.
