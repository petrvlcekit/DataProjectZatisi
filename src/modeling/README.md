# Modeling Module

This folder contains both the current runtime scoring path and legacy/reference ML scripts from the original CSV-based demo.

## Current Runtime Path

The current application refresh pipeline uses:

```text
score_customers_from_features.py
```

Runtime flow:

```text
features_customer_current
  -> compatibility adapter
  -> existing model artifacts in models/
  -> ml_customer_churn_scores
  -> mart_customer_marketing
```

This is the only modeling script called by `src/pipelines/run_local_refresh.py`.

## Legacy / Reference Scripts

The following scripts are kept for traceability and future ML redesign, but they are not part of the current app refresh:

```text
create_customer_dataset.py
create_customer_app_export.py
score_customers.py
score_customers_split_models.py
train_churn_model.py
train_churn_model_club.py
train_churn_model_nonclub.py
```

They read or write historical CSV files in `data/processed/` and describe how the original demo model dataset and model artifacts were produced.

Do not treat these scripts as the production training pipeline. The future ML rebuild should use historical DuckDB feature snapshots and a documented churn/return target.
