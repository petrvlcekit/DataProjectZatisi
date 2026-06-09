# Marketing Mart

The marketing mart is the customer-facing analytical table used by the Streamlit app.

It combines:

- refreshed ML churn scores
- current customer features
- campaign recommendation rules

The current implementation refreshes scoring with existing model files. It does not retrain the ML model.

## Current Table

### `mart_customer_marketing`

One row:

- One scored customer available for dashboard filtering and campaign audience selection.

Built from:

- `ml_customer_churn_scores`
- `features_customer_current`

Current row count:

- 14,723

This matches the current scored customer table.

Population rule:

- The mart contains only customers created from Apetee reservations or Septim/POS visits.
- Mailkit-only IDs are excluded from the mart. Mailkit metrics are attached only for matching restaurant customers.

Current column count:

- 62

## Important Business Rule

Club status in the mart is taken from `features_customer_current`, not from the legacy score file.

Reason:

- The legacy score file could mark some `PRIVATE` / `LOCAL` customers as club customers.
- The core/features layer now treats `PRIVATE` and `LOCAL` as non-club local/prospect customers.

## Current Columns Used By Streamlit

Examples:

- `id_zakaznika`
- `model_pouzity`
- `churn_risk`
- `pravdepodobnost_navratu`
- `churn_segment`
- `priorita_kontaktu`
- `kampanovy_segment`
- `podsegment_kampane`
- `tema_kampane`
- `emailovy_uhel`
- `doporucena_akce`
- `personalizacni_duvod`
- `je_v_klubu`
- `segment`
- `oblibena_restaurace`
- `oblibeny_casovy_usek`
- `posledni_rezervace`
- `dny_od_posledni_rezervace`
- `pocet_rezervaci`
- `celkova_utrata`
- `pocet_rezervaci_90d`
- `pocet_uctu`
- `prumerna_utrata_na_ucet`
- `pocet_objednanych_polozek`
- `nejcastejsi_kategorie_polozky`
- `pocet_emailu`
- `pocet_email_reakci`
- `pocet_email_click`
- `pocet_bounce`
- `email_marketing_allowed`
- `email_suppression_reason`
- `email_click_rate`
- `customer_segment_type`
- `is_local_prospect`
- `feature_date`

The app data loader renames `doporucena_akce` to `doporučená_akce` for UI compatibility.

`email_marketing_allowed` and `email_suppression_reason` are analytical suppression fields derived from available Mailkit signals. They help the UI and export avoid contacting customers with unsubscribe, spam report, or bounce signals. This is not a replacement for an official consent-management process.

## Current Streamlit Views

The Streamlit app reads the expanded mart and exposes:

- overview KPIs
- churn explorer
- segmentation view
- email engagement view
- customer table
- customer 360 detail
- configurable export

## Campaign Recommendation Logic

The current mart uses rule-based campaign recommendations.

Inputs include:

- churn segment
- corrected club status
- reservation recency/frequency
- favorite restaurant
- favorite visit time
- order item category counts
- total spend

Current campaign segments include:

- `neklubovy_jednorazovy`
- `vecere`
- `obed`
- `odpoledni_navsteva`
- `brunch`
- `lunch`
- `vino`
- `kava_dezert`

This should later become a configurable marketing rules table if the company wants non-technical users to maintain campaign logic.

## Build Command

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.transformations.marts.build_marketing_mart
```

Normally this is called by:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh
```

## Current Validation Result

```text
ml_customer_churn_scores: 14,723
mart_customer_marketing: 14,723
duplicate_customer_ids: 0
```

Churn distribution:

```text
stredni riziko    8,465
vysoke riziko     5,878
nizke riziko        380
```

Club distribution:

```text
ne / unknown                         10,595
ano / 21 LOVER                        1,599
ano / 22 ELITE                          877
ano / club_old                          780
ano / self checked member               371
ano / 10 GOLD MEMBERSHIP                208
ne / private                             83
ne / known_nonclub                       79
ne / local                               69
ano / 13 GREEN MEMBERSHIP                57
ano / 23 ELITE VIP                        4
ano / 12 GOLD MEMBERSHIP BEZ BODU         1
```

Priority distribution:

```text
nizsi        12,526
vysoka        1,167
stredni         649
nizka           380
velmi vysoka      1
```

## Current Limitations

- Recommendation logic is rule-based in Python.
- Contact details and consent/suppression logic are not joined yet.
- Mailkit sending/export integration is not implemented yet.
- Current ML scoring uses a compatibility adapter from the new feature table into the legacy model input shape.
- Future ML upgrades should replace the scoring layer with models trained directly on the new feature layer.
