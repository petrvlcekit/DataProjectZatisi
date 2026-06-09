# Scoring Layer

The scoring layer refreshes customer churn scores from the current feature layer.

It does not train a new model.

## Current Implementation

Current module:

```text
src/modeling/score_customers_from_features.py
```

Build command:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.modeling.score_customers_from_features
```

The module:

1. Reads `features_customer_current` from DuckDB.
2. Converts the current feature table into the legacy model input shape.
3. Loads the existing trained `joblib` models from `models/`.
4. Scores club customers with the club model.
5. Scores non-club/private/local/unknown customers with the non-club model.
6. Replaces `ml_customer_churn_scores`.

## Current Models

Current model files:

```text
models/churn_model_club_random_forest.joblib
models/churn_model_nonclub_random_forest.joblib
```

Current model version written to the database:

```text
legacy_split_random_forest_feature_adapter_v1
```

## Current Output

Output table:

```text
ml_customer_churn_scores
```

Current row count:

```text
14,723
```

Current split:

```text
club:     3,897
nonclub: 10,826
```

## Important Limitation

The current trained models were built on the older demo dataset shape.

The new scoring module therefore contains a compatibility adapter:

```text
features_customer_current
  -> legacy model input columns
  -> existing joblib model
  -> ml_customer_churn_scores
```

This is acceptable as a transition step, because it makes churn risk refresh after every new import.

Future improvement:

- train new models directly on the cleaned `features_customer_current` / historical feature tables
- store model metadata
- add reason codes or explainability columns
- validate model quality on holdout periods

## Pipeline Position

Current refresh order:

```text
core
  -> features
  -> scoring
  -> marketing mart
  -> validation
```

Training should remain separate from regular imports.

Scoring should run after every accepted data refresh.
