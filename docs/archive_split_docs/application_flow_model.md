# Application Flow Model

This document shows the app as one local analytical system with clear layers.

The central idea is:

```text
CSV exports -> Streamlit import -> pipeline -> DuckDB analytical warehouse -> Streamlit analytics UI
```

## 1. Whole System View

```mermaid
flowchart LR
    Sources["Source-system CSV exports<br/>Apetee / SEPTIM POS / Mailkit"]
    ImportUI["Streamlit import UI<br/>manual batch upload"]
    Pipeline["Local refresh pipeline<br/>validate, load, transform, score"]
    Warehouse["DuckDB local analytical warehouse"]
    AnalyticsUI["Streamlit analytics UI<br/>dashboards, churn explorer, segments, Customer 360, export"]

    Sources --> ImportUI
    ImportUI --> Pipeline
    Pipeline --> Warehouse
    Warehouse --> AnalyticsUI
    AnalyticsUI -. "user can start new import" .-> ImportUI
```

## 2. DuckDB As A Local Analytical Warehouse

```mermaid
flowchart TD
    subgraph DuckDB["DuckDB: local analytical database"]
        Metadata["Import metadata<br/>import_batches<br/>import_files<br/>import_validation_results"]

        Stage["Staging layer<br/>stg_reservations<br/>stg_orders<br/>stg_mailkit_sends<br/>stg_mailkit_responses<br/>stg_mailkit_bounces<br/>stg_campaign_details"]

        Core["Core / clean analytical layer<br/>core_customers<br/>core_reservations<br/>core_orders<br/>core_order_items<br/>core_email_*<br/>core_campaigns"]

        Features["Feature layer<br/>features_customer_current"]

        Scores["ML scoring output<br/>ml_customer_churn_scores"]

        Mart["Marketing data mart<br/>mart_customer_marketing"]
    end

    Metadata --> Stage
    Stage --> Core
    Core --> Features
    Features --> Scores
    Features --> Mart
    Scores --> Mart
```

Customer population rule:

```text
core_customers is built from Apetee reservations and SEPTIM/POS only.
Mailkit feeds email activity tables and email features, but Mailkit-only IDs do not create customers.
```

## 3. Warehouse Layer Responsibilities

| Layer | Meaning | What belongs here | What should not belong here |
| --- | --- | --- | --- |
| Import metadata | Audit trail of loaded files and validation results | file hashes, upload time, warning/error messages, period ranges | customer analytics |
| Staging | Source-normalized tables | renamed columns, parsed dates, typed numeric fields, raw customer IDs | heavy business logic, ML features |
| Core / clean analytical layer | Stable business entities | customers, reservations, orders, order items, email events, campaigns | source CSV quirks, UI-specific fields |
| Feature layer | Customer-level analytical aggregates | recency, frequency, spend, engagement, preferences | final marketing wording |
| ML scoring output | Model predictions | churn risk, return probability, model version, score date | raw data cleanup |
| Marketing mart | Final UI-facing table | one row per customer, churn segment, campaign segment, recommended action, display metrics | source-specific technical columns |

## 4. Pipeline Order

```mermaid
flowchart TD
    Start["User confirms import or refresh"] --> Import["Optional: import selected CSV files into staging"]
    Import --> Core["Rebuild core analytical layer"]
    Core --> Features["Rebuild feature layer"]
    Features --> ML["Score churn model"]
    ML --> Mart["Rebuild marketing mart"]
    Mart --> Report["Write pipeline report"]
    Report --> UI["Streamlit reloads updated mart"]
```

## 5. ML And Segmentation Are Different Things

```mermaid
flowchart TD
    Features["features_customer_current"]
    Model["ML churn model<br/>predicts churn risk"]
    Rules["Business segmentation rules<br/>campaign grouping, contact priority, recommended action"]
    Scores["ml_customer_churn_scores"]
    Mart["mart_customer_marketing"]

    Features --> Model
    Model --> Scores
    Features --> Rules
    Scores --> Mart
    Rules --> Mart
```

The churn model predicts risk. Business segmentation turns customer attributes and risk into practical marketing groups and recommended actions.

These should stay conceptually separate, even if the current implementation still mixes some recommendation logic inside the mart-building step.

## 6. Main Design Rule

The Streamlit analytics UI should read from `mart_customer_marketing`.

It should not clean raw CSVs, build features, or score models directly. Those jobs belong to the pipeline and DuckDB warehouse layers.
