# Local Database Setup

The near-term app should use a local DuckDB database file.

Recommended path:

```text
data/warehouse/zatisi_analytics.duckdb
```

## Install Dependencies

Create or activate the virtual environment, then install requirements:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

DuckDB is installed through the Python package `duckdb`; there is no separate database server to install.

## Initialize The Database

After dependencies are installed:

```powershell
.\.venv\Scripts\python.exe -m src.database.initialize
```

This creates the local database file and the initial schema.

## Bootstrap Current Demo Data

The current demo still produces CSV outputs in `data/processed`. To load those outputs into the local DuckDB database:

```powershell
.\.venv\Scripts\python.exe -m src.database.bootstrap_legacy
```

This loads:

- `data/processed/customer_churn_scores_split.csv` into `ml_customer_churn_scores`.
- `data/processed/customer_app_export.csv` into `mart_customer_marketing`.

This is a bridge from the current CSV demo to the future database-backed app.

## Refresh Analytical Layers

After staging/core/feature/mart code is available, use the local refresh runner:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh
```

This rebuilds:

- core analytical tables
- `features_customer_current`
- `ml_customer_churn_scores`
- `mart_customer_marketing`

It uses the existing trained model files and refreshes scores in `ml_customer_churn_scores`.

It does not retrain ML models.

The Streamlit app does not need to run this command on every startup. It reads the latest persisted state from DuckDB.

## What Is Stored In The Local Database

The first schema creates foundations for:

- Import batch metadata.
- Uploaded file metadata.
- Rejected import rows.
- Internal customers.
- Customer contacts.
- Source-system ID mapping.
- Customer match review.
- Staging tables.
- Core analytical tables.
- Feature tables.
- Churn score table.
- Marketing mart table.

Personal/contact data should stay in identity/contact tables. Analytical tables should use internal `customer_id`.

## Windows Standalone App Note

For business users on Windows 11, the future packaged app can include:

- Python runtime or bundled executable.
- Streamlit app.
- DuckDB Python package.
- Local `.duckdb` database file.
- A `start_app.bat` or packaged launcher.

No database server is required for the local DuckDB version.
