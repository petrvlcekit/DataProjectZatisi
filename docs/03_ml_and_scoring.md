# ML And Scoring

This document explains the current scoring layer, which script is active in the app refresh, and which scripts are legacy/reference material from the original CSV demo.

## Current State

The app currently produces churn/risk scores after each successful refresh.

Implemented in:

```text
src/modeling/score_customers_from_features.py
```

This is the current runtime scoring path. It is the only modeling script called by:

```text
src/pipelines/run_local_refresh.py
```

Current input:

```text
features_customer_current
```

Current output:

```text
ml_customer_churn_scores
```

The marketing mart then joins the scores into:

```text
mart_customer_marketing
```

## Current Models

The current scoring reuses trained model files:

```text
models/churn_model_club_random_forest.joblib
models/churn_model_nonclub_random_forest.joblib
```

The new DuckDB feature layer is adapted into the original model input shape.

This is useful because:

- the app can refresh scores after new imports
- UI development can continue
- marketing can test workflows and reports

Future improvement is possible because:

- current features are a current snapshot, not historical training examples
- the next ML iteration should use historical feature snapshots
- churn/return labels can be refined with more production data and business feedback
- model probabilities can be calibrated and thresholds tuned for campaign decisions

## Legacy / Reference Modeling Scripts

The following scripts are retained only for traceability and future ML redesign:

```text
src/modeling/create_customer_dataset.py
src/modeling/create_customer_app_export.py
src/modeling/score_customers.py
src/modeling/score_customers_split_models.py
src/modeling/train_churn_model.py
src/modeling/train_churn_model_club.py
src/modeling/train_churn_model_nonclub.py
```

They belong to the original CSV-based demo workflow and read/write files in:

```text
data/processed/
```

They should not be described as the current app runtime. The current app runtime is:

```text
features_customer_current
  -> score_customers_from_features.py
  -> ml_customer_churn_scores
  -> build_marketing_mart.py
  -> mart_customer_marketing
```

## Club vs Non-Club Logic

The current app separates club and non-club customers because their data coverage is different.

Current observed population:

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

Interpretation:

- club customers often have POS spend and visit data
- non-club customers mostly exist through reservations
- POS data for non-club customers is exceptional and should be treated carefully

Final ML should probably use different modeling logic:

```text
club customers     -> churn / inactivity risk
non-club customers -> return or conversion propensity
```

## Current Risk And Priority

The current mart contains risk and priority fields derived from demo model scores and business rules.

Business meaning:

- risk answers how likely the customer is to become inactive or not return
- priority answers how important it is to act on that customer

Priority should not be based only on risk. It should also consider:

- customer value
- segment
- recent activity
- email eligibility
- contact frequency
- marketing relevance

## What Final ML Needs

Before retraining, add historical datasets:

```text
customer_activity_events
features_customer_monthly
training_customer_churn_monthly
```

Recommended unified activity definition:

```text
valid Apetee reservation OR SEPTIM/POS visit = customer activity
```

Keep separate feature groups:

- reservation recency/frequency
- POS visit recency/frequency
- spend and item behavior
- unified activity recency/frequency
- email engagement
- customer segment

Recommended labels:

```text
returned_next_180d
returned_next_365d
days_to_next_activity
```

## Main ML Open Decisions

- What exactly means churn for a restaurant customer?
- Should no reservation but POS activity count as retained? Probably yes.
- Should cancelled/waiting-list/no-show reservations count as activity? Probably no, but status mapping must be confirmed.
- Should large group/corporate visits be excluded or modeled separately?
- Should non-club customers be scored as churn risk or return propensity?
- How should score thresholds map to marketing actions?
