# Churn Risk And Contact Priority

This document explains how churn risk, return probability, risk segment, and contact priority currently work in the app.

It is written for business users and analysts, but it is based on the current implementation in code.

Current implementation files:

```text
src/modeling/score_customers_from_features.py
src/transformations/marts/build_marketing_mart.py
```

## 1. Key Terms

| Field | Business meaning |
| --- | --- |
| `pravdepodobnost_navratu` | Model-estimated probability that the customer will return |
| `churn_risk` | Model-estimated risk that the customer will not return |
| `churn_segment` | Low/medium/high risk label derived from `churn_risk` |
| `priorita_kontaktu` | Business priority for marketing contact |

Important:

`churn_risk` is not an overall company churn rate.

It is an individual customer-level model score between 0 and 1.

## 2. How Churn Risk Is Calculated

The model predicts probability of return:

```text
pravdepodobnost_navratu
```

The app then calculates:

```text
churn_risk = 1 - pravdepodobnost_navratu
```

Examples:

| Probability of return | Churn risk | Business interpretation |
| --- | --- | --- |
| `0.90` | `0.10` | Customer is likely to return |
| `0.50` | `0.50` | Uncertain / medium risk |
| `0.20` | `0.80` | Customer is unlikely to return |

## 3. Which Model Is Used

The current scoring process uses two existing trained Random Forest models:

```text
models/churn_model_club_random_forest.joblib
models/churn_model_nonclub_random_forest.joblib
```

The app splits customers into two groups:

| Customer type | Model used |
| --- | --- |
| Club customers | Club churn model |
| Non-club, private, local, unknown customers | Non-club churn model |

The model output is stored in:

```text
ml_customer_churn_scores
```

Important current limitation:

- The models were trained on the older demo dataset shape.
- The current app uses a compatibility adapter from `features_customer_current` into the legacy model input shape.
- This makes scoring refresh after every import possible, but it is not the final ideal ML architecture.

## 4. What Inputs The Current Scoring Uses

The scoring module reads:

```text
features_customer_current
```

The current model input includes customer behavior signals such as:

- number of reservations
- reservations in the last 30/90/180/365 days
- days since last reservation
- length of customer relationship
- favorite restaurant
- favorite visit time
- number of POS accounts/orders
- total spend
- average spend
- ordered item/category behavior
- email sends
- email responses
- bounces, unsubscribe, and spam-report signals

The exact feature adapter is implemented in:

```text
prepare_base_scoring_frame()
```

inside:

```text
src/modeling/score_customers_from_features.py
```

## 5. Risk Segment Rules

The app converts numeric churn risk into a simple label:

| `churn_risk` range | `churn_segment` |
| --- | --- |
| `0.00` to `0.33` | `nízké riziko` |
| `0.33` to `0.66` | `střední riziko` |
| `0.66` to `1.00` | `vysoké riziko` |

Examples:

| `churn_risk` | Segment |
| --- | --- |
| `0.25` | `nízké riziko` |
| `0.50` | `střední riziko` |
| `0.80` | `vysoké riziko` |

These thresholds are fixed rules in the current code.

They are not currently optimized by business value or model calibration.

## 6. What Contact Priority Means

`priorita_kontaktu` is not a model prediction.

It is a business rule that decides how important it is to act on a customer.

It answers:

```text
Which risky customers should marketing care about first?
```

This is different from churn risk.

High churn risk means:

```text
The model thinks the customer may not return.
```

High contact priority means:

```text
The customer is worth contacting soon because of risk and business value/context.
```

## 7. Contact Priority Rules

Current implementation:

```text
src/transformations/marts/build_marketing_mart.py
```

Function:

```text
get_contact_priority()
```

Current rules:

| Condition | Contact priority |
| --- | --- |
| High risk + club customer + total spend over 30,000 | `velmi vysoká` |
| High risk + club customer | `vysoká` |
| High risk + at least 2 reservations | `vysoká` |
| High risk + last reservation within 365 days | `střední` |
| High risk | `nižší` |
| Medium risk | `nižší` |
| Otherwise | `nízká` |

In simplified logic:

```text
priority =
  churn segment
  + club status
  + spend
  + reservation count
  + recency
```

## 8. Example Customers

### Example 1: Very High Priority

```text
churn_risk = 0.85
churn_segment = vysoké riziko
club customer = yes
total spend = 50,000
```

Result:

```text
priorita_kontaktu = velmi vysoká
```

Business interpretation:

- The customer is risky.
- The customer is a club member.
- The customer has high value.
- Marketing should treat this as a strong retention opportunity.

### Example 2: High Risk But Lower Priority

```text
churn_risk = 0.90
churn_segment = vysoké riziko
club customer = no
reservation count = 1
last reservation = more than 365 days ago
```

Result:

```text
priorita_kontaktu = nižší
```

Business interpretation:

- The customer is unlikely to return.
- But they may not be commercially important enough for high-priority retention.
- They can still be included in broad reactivation campaigns.

### Example 3: High Priority Non-Club Customer

```text
churn_risk = 0.75
churn_segment = vysoké riziko
club customer = no
reservation count = 3
```

Result:

```text
priorita_kontaktu = vysoká
```

Business interpretation:

- The customer is non-club but has repeated visits.
- They may be a valuable local/prospect customer.
- Marketing may want to reactivate them or move them toward loyalty.

## 9. How This Appears In The Marketing Mart

The final Streamlit app reads:

```text
mart_customer_marketing
```

Relevant columns:

| Column | Meaning |
| --- | --- |
| `churn_risk` | Numeric customer risk score |
| `pravdepodobnost_navratu` | Numeric probability of return |
| `churn_segment` | Low/medium/high risk label |
| `priorita_kontaktu` | Business contact priority |
| `kampanovy_segment` | Campaign-oriented customer group |
| `doporucena_akce` | Suggested marketing action |
| `personalizacni_duvod` | Human-readable reason for personalization |

The mart is sorted by:

```text
priorita_kontaktu
churn_risk
id_zakaznika
```

So higher-priority customers appear before lower-priority customers, and within the same priority the riskier customers appear first.

## 10. Current Business Interpretation

The current logic is useful for a demo and for early analytical workflows because it separates two questions:

```text
Who is likely to churn?
Who is worth contacting first?
```

This is a good design direction.

However, the current thresholds and priority rules should be treated as configurable business assumptions, not final truth.

## 11. Current Limitations

### Model Explanation

The current app does not yet provide true model reason codes.

It shows marketing-oriented explanations such as preferred restaurant, visit time, item preferences, or recency. These are useful for personalization, but they are not a formal explanation of why the model predicted high risk.

Future improvement:

- add risk reason codes
- add feature contribution/explainability
- show top factors behind churn risk

### Model Training

The current scoring refresh uses existing models.

It does not retrain the model after each import.

Future improvement:

- train new models directly on the cleaned feature layer
- evaluate model quality on holdout periods
- store model versions and metrics

### Risk Thresholds

Current risk segments use fixed thresholds:

```text
0.33
0.66
```

Future improvement:

- calibrate thresholds by business capacity
- define "top N customers to contact"
- optimize thresholds by campaign ROI or retention value

### Priority Rules

Current priority rules are hard-coded in Python.

Future improvement:

- move business rules into a configurable table
- let marketing adjust thresholds such as high spend or recency
- add suppression rules, for example no email after unsubscribe/spam report

