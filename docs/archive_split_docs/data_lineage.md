# Data Lineage

Tento dokument popisuje aktualni datovy rodokmen aplikace: odkud data prichazeji, jak se transformuji mezi vrstvami DuckDB a jak konci ve Streamlit analytice a exportu.

Dokument popisuje stav po poslednim refreshi lokalni databaze:

| Vrstva / tabulka | Pocet radku |
|---|---:|
| `stg_reservations` | 18 968 |
| `stg_orders` | 48 662 |
| `stg_mailkit_sends` | 491 558 |
| `stg_mailkit_responses` | 421 425 |
| `stg_mailkit_bounces` | 1 598 |
| `stg_campaign_details` | 3 422 |
| `core_customers` | 14 723 |
| `core_reservations` | 18 968 |
| `core_orders` | 10 230 |
| `core_order_items` | 48 662 |
| `features_customer_current` | 14 723 |
| `ml_customer_churn_scores` | 14 723 |
| `mart_customer_marketing` | 14 723 |

## 1. Executive Summary

```text
Source CSV exports
  Apetee reservations
  Septim POS item lines
  Mailkit sends / responses / bounces / campaigns

        |
        v

Import metadata + staging
  import_batches / import_files
  stg_reservations / stg_orders / stg_mailkit_*

        |
        v

Core analytical entities
  core_customers
  core_reservations
  core_orders + core_order_items
  core_email_sends / responses / bounces
  core_campaigns

  Mailkit is enrichment/reference data only; it does not create customers.

        |
        v

Customer feature layer
  features_customer_current

        |
        v

ML scoring
  ml_customer_churn_scores

        |
        v

Marketing mart
  mart_customer_marketing

        |
        v

Streamlit UI
  analytics views
  customer detail
  export
  import workflow
```

## 2. Source Systems

### 2.1 Apetee

Business meaning:

- Reservation system.
- One row is one reservation record / reservation request.
- Some historical exports have limited status/segment information.

Current raw files:

| File | Source type | Loaded into |
|---|---|---|
| `data/raw/rezervace.csv` | `apetee_reservations_v1` | `stg_reservations` |
| `data/raw/rezervace_2.csv` | `apetee_reservations_v2` | `stg_reservations` |
| `data/raw/rezervace_3.csv` | `apetee_reservations_v3` | `stg_reservations` |
| `data/raw/rezervace_4.csv` | `apetee_reservations_v4` | `stg_reservations` |
| `data/raw/rezervace_5.csv` | `apetee_reservations_v5` | `stg_reservations` |

### 2.2 Septim POS

Business meaning:

- POS / cash register source.
- One raw row is one item line on a POS account/visit.
- Multiple identical item rows can be valid if the same item was ordered multiple times.

Current raw file decision:

| File | Status | Reason |
|---|---|---|
| `data/raw/objednavky.csv` | excluded from current build | covered by `objednavky_2.csv`; would double count overlapping POS data |
| `data/raw/objednavky_2.csv` | active POS source | wider historical period and already cleaned from zero-price menu/component rows |

Current active POS source:

- `data/raw/objednavky_2.csv`
- Covers roughly `2024-01-01` to `2026-03-31`
- Loaded into `stg_orders`

### 2.3 Mailkit

Business meaning:

- Email send and response system.
- Used for email activity, engagement, bounce/suppression signals, and later campaign impact analysis.

Current raw files:

| File | Source type | Loaded into |
|---|---|---|
| `data/raw/mailkit.csv` | `mailkit_sends` | `stg_mailkit_sends` |
| `data/raw/mailkit_2.csv` | `mailkit_sends` | `stg_mailkit_sends` |
| `data/raw/mailkit_responses.csv` | `mailkit_responses` | `stg_mailkit_responses` |
| `data/raw/mailkit_responses_2.csv` | `mailkit_responses` | `stg_mailkit_responses` |
| `data/raw/mailkit_bounce_responses.csv` | `mailkit_bounces` | `stg_mailkit_bounces` |
| `data/raw/mailkit_bounce_responses_2.csv` | `mailkit_bounces` | `stg_mailkit_bounces` |
| `data/raw/campaign_details.csv` | `mailkit_campaign_details` | `stg_campaign_details` |
| `data/raw/campaign_details_2.csv` | `mailkit_campaign_details` | `stg_campaign_details` |

## 3. Physical Data Flow

```mermaid
flowchart TD
    A1[Apetee CSVs] --> I[Import pipeline]
    A2[Septim POS CSVs] --> I
    A3[Mailkit CSVs] --> I

    I --> M1[import_batches]
    I --> M2[import_files]
    I --> M3[import_validation_results]

    I --> S1[stg_reservations]
    I --> S2[stg_orders]
    I --> S3[stg_mailkit_sends]
    I --> S4[stg_mailkit_responses]
    I --> S5[stg_mailkit_bounces]
    I --> S6[stg_campaign_details]

    S1 --> C1[core_reservations]
    S2 --> C2[core_orders]
    S2 --> C3[core_order_items]
    S3 --> C4[core_email_sends]
    S4 --> C5[core_email_responses]
    S5 --> C6[core_email_bounces]
    S6 --> C7[core_campaigns]

    S1 --> C0[core_customers]
    S2 --> C0
    C0 --> F[features_customer_current]
    C1 --> F
    C2 --> F
    C3 --> F
    C4 --> F
    C5 --> F
    C6 --> F

    F --> ML[ml_customer_churn_scores]
    F --> MART[mart_customer_marketing]
    ML --> MART
    MART --> UI[Streamlit analytics and export]
```

## 4. Import Metadata Lineage

Every imported file creates metadata:

| Table | Meaning |
|---|---|
| `import_batches` | one import action / batch |
| `import_files` | one imported file with detected type and file hash |
| `import_validation_results` | warnings/errors from validation |
| `import_rejected_rows` | reserved for rejected source rows |

Important metadata columns:

| Metadata column | Meaning |
|---|---|
| `batch_id` | import run identifier |
| `file_id` | imported file identifier |
| `file_hash` | duplicate-file detection |
| `original_file_name` | original imported path |
| `source_row_number` | row number within transformed staging file |
| `row_hash` | row-level staging identity |

These columns make it possible to trace many core records back to original imported file and source row.

## 5. Source To Staging Lineage

### 5.1 Apetee To `stg_reservations`

Supported raw formats:

| Raw variant | Required raw columns | Main staging columns |
|---|---|---|
| `apetee_reservations_v1` | `Restaurant`, `Date`, `Time`, `Guests`, `Status`, `Table`, `Segment`, `ID` | `restaurace`, `datum`, `cas`, `osoby`, `status`, `stoly`, `segment`, `id_zakaznika` |
| `apetee_reservations_v2` | `Datum`, `Osoby`, `Stoly`, `Status`, `Klub`, `Restaurace`, `ID_customer` | `datum`, `cas`, `osoby`, `stoly`, `status`, `segment`, `restaurace`, `id_zakaznika` |
| `apetee_reservations_v3` | `Datum a cas`, `Osoby`, `Stoly`, `Stav`, `Klub`, `ID_customer` | `restaurace = V Zatisi`, `datum`, `cas`, `osoby`, `stoly`, `status`, `segment`, `id_zakaznika` |
| `apetee_reservations_v4` | `Datum a cas`, `Osoby`, `ID` | `restaurace = V Zatisi`, `datum`, `cas`, `osoby`, `id_zakaznika` |
| `apetee_reservations_v5` | `Datum a cas`, `Osoby`, `ID klic`, `Jazyk` | `restaurace = Mlynec`, `datum`, `cas`, `osoby`, `id_zakaznika`, `jazyk` |

Staging normalization:

| Raw value | Normalized `segment` |
|---|---|
| `Ano` | `club_old` |
| `Yes` | `club_old` |
| `Self-checked Member` | `self checked member` |
| other values | trimmed original text |

### 5.2 Septim To `stg_orders`

Raw-to-staging mapping:

| Raw column | Staging column | Notes |
|---|---|---|
| `Date` | `datum` | parsed as `%d.%m.%Y` |
| `ID_customer` | `id_zakaznika` | main customer key |
| `RecordNumber` | `ucet` | POS account/visit number |
| `City` | `mesto` | optional descriptive field |
| `SourceKey` or `CenterKey` | `source_key` | restaurant/source key |
| `RecipeDescription` | `polozka` | POS item name |
| `PriceCategoryKey` | `cenova_kategorie` | raw price/category key |
| `Segment` or `Name` | `segment` | customer segment; not dependent on source key column |
| `AmountWithVAT` | `utrata` | item amount |
| `DinnerLunchKey` | `obed_vecere` | lunch/dinner key |
| `Language` | `jazyk` | optional |
| `NumberOfCovers` | `number_of_covers` | meaning not confirmed as true guest count |

Segment column rule:

```text
if Segment exists:
    use Segment
elif Name exists:
    use Name
else:
    validation/import error
```

POS restaurant mapping:

| `source_key` | Restaurant |
|---|---|
| `121` | `V Zatisi` |
| `1211` | `V Zatisi` |
| `123` | `Mlynec` |
| `1231` | `Mlynec` |
| other/null | null / unknown |

POS lunch/dinner mapping:

| `obed_vecere` / `DinnerLunchKey` | Core value |
|---|---|
| `0` | `lunch` |
| `1` | `dinner` |
| other/null | `unknown` |

### 5.3 Mailkit To Staging

Mailkit sends:

| Raw / staging concept | Staging column |
|---|---|
| customer ID | `id_zakaznika` |
| send date | `message_date`, `date_sent`, `email_date` |
| send/campaign IDs | `id_send`, `id_email`, `id_message`, `id_send_message` |
| campaign text | `campaign_name`, `subject` |
| recipient geo | `country`, `city`, `s_country`, `s_city` |

Mailkit responses:

| Raw / staging concept | Staging column |
|---|---|
| customer ID | `id_zakaznika` |
| event type | `event_type` |
| event date | `event_date` |
| campaign/message IDs | `id_send`, `id_email`, `id_message`, `id_send_message` |
| link metadata | `link_type`, `link_url`, `link_text`, `id_url`, `id_log` |

Mailkit bounces:

| Raw / staging concept | Staging column |
|---|---|
| customer ID | `id_zakaznika` |
| send/message IDs | `id_send`, `id_send_message`, `id_email`, `id_message` |
| bounce status | `recipient_status`, `bounce_cat`, `status`, `text_status`, `remote_mta` |

## 6. Staging To Core Lineage

### 6.1 `core_customers`

Inputs:

- `stg_reservations.id_zakaznika`, `segment`, `datum`
- `stg_orders.id_zakaznika`, `segment`, `datum`

Mailkit is not used to create customers in `core_customers`. It is loaded and kept as email activity/reference data only. Email metrics are attached later only for customers who already exist from Apetee or Septim/POS.

Rules:

| Core column | Rule |
|---|---|
| `customer_id` | `id_zakaznika` |
| `first_seen_at` | min date across reservations and POS |
| `last_seen_at` | max date across reservations and POS |
| `club_status_source` | `derived_from_staging_segment` |

Segment selection:

1. If the customer has any club segment, use the most recent club segment.
2. Else if the customer has `private` or `local`, use the most frequent private/local value.
3. Else use the most frequent non-empty segment.

Segment classification:

| Segment pattern | `is_club_member` | `club_segment` | `customer_segment_type` | `is_local_prospect` |
|---|---:|---|---|---:|
| null/empty | false | null | `unknown` | false |
| contains `private` | false | null | `private` | true |
| contains `local` | false | null | `local` | true |
| `club_old` | true | `club_old` | `club` | false |
| `self checked member` | true | `self checked member` | `club` | false |
| contains `membership`, `elite`, `lover`, `gold`, `green` | true | original segment | `club` | false |
| other known segment | false | null | `other_known` | false |

### 6.2 `core_reservations`

Input:

- `stg_reservations`

Core mapping:

| Core column | Source |
|---|---|
| `reservation_id` | hash of batch/file/row/customer/date/time |
| `customer_id` | `stg_reservations.id_zakaznika` |
| `restaurant_name` | `stg_reservations.restaurace` |
| `reservation_datetime` | `datum + cas` |
| `reservation_date` | `datum` |
| `reservation_time` | `cas` |
| `party_size` | `osoby` |
| `reservation_status` | `status` |
| `raw_segment` | `segment` |
| `batch_id`, `file_id`, `source_row_number` | import lineage columns |

### 6.3 `core_orders` And `core_order_items`

Input:

- `stg_orders`

`core_orders` is POS account/visit level.

| Core column | Source / rule |
|---|---|
| `order_id` | hash of `id_zakaznika`, `datum`, `ucet`, `source_key` |
| `customer_id` | first `id_zakaznika` within order |
| `order_date` | first `datum` within order |
| `account_number` | first `ucet` |
| `source_key` | first `source_key` |
| `dinner_lunch_key` | first `obed_vecere` |
| `restaurant_name` | source key mapping |
| `visit_time_bucket` | dinner/lunch key mapping |
| `covers` | max `number_of_covers` within order |
| `total_amount` | sum `utrata` within order |
| `raw_segment` | first `segment` |

`core_order_items` is POS item level.

| Core item column | Source |
|---|---|
| `order_item_id` | hash of batch/file/row/row_hash |
| `order_id` | generated order ID |
| `customer_id` | `stg_orders.id_zakaznika` |
| `order_date` | `stg_orders.datum` |
| `item_name` | `stg_orders.polozka` |
| `amount` | `stg_orders.utrata` |
| `price_category` | `stg_orders.cenova_kategorie` |
| `batch_id`, `file_id`, `source_row_number` | import lineage columns |

### 6.4 Core Email Tables

`core_email_sends`:

| Core column | Source |
|---|---|
| `customer_id` | `stg_mailkit_sends.id_zakaznika` |
| `campaign_id` | generated from `id_send` |
| `message_date`, `date_sent` | staging send dates |
| `campaign_name`, `subject` | Mailkit campaign text |
| `message_status`, `country`, `city` | Mailkit metadata |

`core_email_responses`:

| Core column | Source / rule |
|---|---|
| `customer_id` | direct `id_zakaznika` or matched by `id_send_message` to sends |
| `customer_match_method` | direct or inferred match method |
| `campaign_id` | generated from `id_send` |
| `event_type` | Mailkit response type |
| `event_date` | response timestamp |
| `link_type`, `link_url` | link metadata |

`core_email_bounces`:

| Core column | Source / rule |
|---|---|
| `customer_id` | direct `id_zakaznika` or matched by `id_send_message` to sends |
| `campaign_id` | generated from `id_send` |
| `recipient_status`, `bounce_cat`, `status`, `text_status`, `remote_mta` | bounce diagnostics |

## 7. Core To Feature Lineage

`features_customer_current` is one row per `customer_id` from `core_customers`.

Mailkit-only IDs do not appear in the feature layer. Email features are attached only when a Mailkit customer ID matches a customer already created from Apetee reservations or Septim/POS visits.

### 7.1 Feature Date

`feature_date` is the maximum date across:

- `core_reservations.reservation_date`
- `core_orders.order_date`
- `core_email_sends.message_date`
- `core_email_responses.event_date`

### 7.2 Reservation Features

Reservation status flags:

| Flag | Rule |
|---|---|
| `is_completed` | status contains `completed`, `zaplaceno`, `confirmed`, `potvrzeno`, `seated` |
| `is_cancelled_or_no_show` | status contains `nedorazil`, `no.show`, `cancel` |
| `is_waitlist` | status contains `cekaci`, `waitlist` |
| `is_analytical_reservation` | not waitlist and not cancelled/no-show |

Reservation feature mapping:

| Feature | Source / calculation |
|---|---|
| `first_reservation_date` | min analytical reservation date |
| `last_reservation_date` | max analytical reservation date |
| `days_since_last_reservation` | `feature_date - last_reservation_date` |
| `reservation_request_count` | count all reservation rows |
| `reservation_count` | count analytical reservation rows |
| `reservation_count_30d/90d/180d/365d` | count analytical reservation rows within date window |
| `waitlist_reservation_count` | sum waitlist flag |
| `completed_reservation_count` | sum completed flag |
| `cancelled_or_no_show_reservation_count` | sum cancelled/no-show flag |
| `total_party_size` | sum `party_size` on analytical reservations |
| `avg_party_size` | average `party_size` on analytical reservations |
| `favorite_restaurant` | most common analytical reservation restaurant, fallback POS restaurant |
| `favorite_visit_time` | most common analytical reservation time bucket, fallback POS lunch/dinner |

Reservation time buckets:

| Reservation hour | Bucket |
|---|---|
| `< 11` | `morning` |
| `11-14` | `lunch` |
| `15-17` | `afternoon` |
| `18-21` | `dinner` |
| `>= 22` | `late` |
| invalid/null | `unknown` |

### 7.3 POS Features

| Feature | Source / calculation |
|---|---|
| `first_order_date` | min `core_orders.order_date` |
| `last_order_date` | max `core_orders.order_date` |
| `days_since_last_order` | `feature_date - last_order_date` |
| `order_count` | count `core_orders` rows |
| `order_count_30d/90d/180d/365d` | count orders within date window |
| `total_spend` | sum `core_orders.total_amount` |
| `avg_spend_per_order` | avg `core_orders.total_amount` |
| `total_covers` | sum `core_orders.covers` |
| `avg_spend_per_cover` | `total_spend / total_covers` |
| `order_item_count` | count `core_order_items` |
| `top_item_category` | most common derived item category |

Important caveat:

- `NumberOfCovers` is not yet confirmed as real guest count. Therefore `avg_spend_per_cover` / `prumerna_utrata_na_osobu` is analytically risky until confirmed with business.

Item category rules:

| Text contains | Category |
|---|---|
| `brunch` | `brunch` |
| `lunch`, `obed`, `oběd` | `lunch` |
| `vino`, `víno`, `wine`, `champagne` | `wine` |
| `espresso`, `kava`, `káva`, `cappuccino` | `coffee` |
| `dezert`, `dessert`, `pannacotta` | `dessert` |
| `voda`, `purezza`, `perliv`, `neperliv` | `water` |
| `degust`, `tasting` | `tasting` |
| otherwise | `other` |

### 7.4 Email Features

| Feature | Source / calculation |
|---|---|
| `email_send_count` | count `core_email_sends` |
| `email_campaign_count` | count distinct campaigns |
| `last_email_send_date` | max `message_date` |
| `email_response_count` | count all `core_email_responses`, including bot events |
| `email_read_count` | count event types `read` and `preview` |
| `email_click_count` | count event type `click` |
| `email_unsubscribe_count` | count event type containing `unsubscribe` |
| `email_spam_report_count` | count event type `spam_report` |
| `email_bounce_count` | count `core_email_bounces` |
| `last_email_response_date` | max `event_date` |
| `email_response_rate` | `email_response_count / email_send_count`, capped at 1 |
| `email_click_rate` | `email_click_count / email_send_count`, capped at 1 |
| `email_bounce_rate` | `email_bounce_count / email_send_count`, capped at 1 |

Bot event rule:

- `botread` is not counted as human read.
- `botclick` is not counted as human click.
- Both can still be included in total response event count.

## 8. Feature To ML Scoring Lineage

Input:

- `features_customer_current`

Output:

- `ml_customer_churn_scores`

Model split:

| Condition | Model file | `model_pouzity` |
|---|---|---|
| `is_club_member = true` | `models/churn_model_club_random_forest.joblib` | `club` |
| otherwise | `models/churn_model_nonclub_random_forest.joblib` | `nonclub` |

Scoring formulas:

| Score column | Calculation |
|---|---|
| `pravdepodobnost_navratu` | model probability for return class |
| `churn_risk` | `1 - pravdepodobnost_navratu` |

Risk segment mapping:

| `churn_risk` range | `churn_segment` |
|---|---|
| `0.00 - 0.33` | `nizke riziko` |
| `0.33 - 0.66` | `stredni riziko` |
| `0.66 - 1.00` | `vysoke riziko` |

Important caveat:

- Current scoring reuses existing trained model files.
- Model training is not part of the refresh pipeline yet.
- This is a compatibility adapter from new feature layer into the legacy model input shape.

## 9. Feature And Score To Marketing Mart

`mart_customer_marketing` is built by joining:

```text
ml_customer_churn_scores.id_zakaznika = features_customer_current.customer_id
```

The mart contains:

- ML outputs
- customer segment flags
- reservation features
- POS/spend features
- email features
- campaign recommendation fields
- export/UI friendly names

### 9.1 Direct Mart Mapping

| Mart column | Source |
|---|---|
| `id_zakaznika` | `ml_customer_churn_scores.id_zakaznika` |
| `model_pouzity` | `ml_customer_churn_scores.model_pouzity` |
| `churn_risk` | `ml_customer_churn_scores.churn_risk` |
| `pravdepodobnost_navratu` | `ml_customer_churn_scores.pravdepodobnost_navratu` |
| `churn_segment` | `ml_customer_churn_scores.churn_segment` |
| `je_v_klubu` | `features_customer_current.is_club_member` mapped true/false to `ano`/`ne` |
| `segment` | display segment from club/private/local/other rules |
| `customer_segment_type` | `features_customer_current.customer_segment_type` |
| `is_local_prospect` | `features_customer_current.is_local_prospect` |
| `oblibena_restaurace` | `features_customer_current.favorite_restaurant` |
| `oblibeny_casovy_usek` | `features_customer_current.favorite_visit_time` mapped to app labels |
| `feature_date` | `features_customer_current.feature_date` |

### 9.2 Campaign Segment Rules

`kampanovy_segment`:

| Rule | Output |
|---|---|
| brunch item share >= 25% or top category brunch | `brunch` |
| lunch item share >= 25% or top category lunch | `lunch` |
| wine item share >= 20% or top category wine | `vino` |
| coffee+dessert item share >= 30% or top category coffee/dessert | `kava_dezert` |
| nonclub and reservation_count <= 1 | `neklubovy_jednorazovy` |
| favorite visit time lunch | `obed` |
| favorite visit time dinner/late | `vecere` |
| favorite visit time afternoon | `odpoledni_navsteva` |
| fallback | `obecna_reaktivace` |

`priorita_kontaktu`:

| Rule | Output |
|---|---|
| high risk + club + spend > 30 000 | `velmi vysoka` |
| high risk + club | `vysoka` |
| high risk + reservation_count >= 2 | `vysoka` |
| high risk + last reservation <= 365 days | `stredni` |
| high risk | `nizsi` |
| medium risk | `nizsi` |
| otherwise | `nizka` |

Email suppression:

| Condition | `email_suppression_reason` | `email_marketing_allowed` |
|---|---|---:|
| spam report count > 0 | `spam_report` | false |
| unsubscribe count > 0 | `unsubscribe` | false |
| bounce count > 0 | `bounce` | false |
| otherwise | `allowed` | true |

Suppression priority:

```text
spam_report > unsubscribe > bounce > allowed
```

## 10. Streamlit Export Lineage

Default export columns come from `mart_customer_marketing`.

| Export column | Mart/source column | Origin |
|---|---|---|
| `id_zakaznika` | `id_zakaznika` | customer key |
| `churn_risk` | `churn_risk` | ML score |
| `pravdepodobnost_navratu` | `pravdepodobnost_navratu` | ML score |
| `churn_segment` | `churn_segment` | ML risk bucket |
| `priorita_kontaktu` | `priorita_kontaktu` | marketing rule |
| `kampanovy_segment` | `kampanovy_segment` | marketing rule |
| `podsegment_kampane` | `podsegment_kampane` | marketing rule |
| `tema_kampane` | `tema_kampane` | campaign topic mapping |
| `emailovy_uhel` | `emailovy_uhel` | campaign text rule |
| `doporučená_akce` | loader rename from `doporucena_akce` | recommended action rule |
| `personalizacni_duvod` | `personalizacni_duvod` | explanation rule |
| `je_v_klubu` | `je_v_klubu` | customer segment |
| `segment` | `segment` | display segment |
| `customer_segment_type` | `customer_segment_type` | normalized customer segment |
| `oblibena_restaurace` | `oblibena_restaurace` | Apetee favorite restaurant with POS fallback |
| `oblibeny_casovy_usek` | `oblibeny_casovy_usek` | Apetee visit time with POS fallback |
| `posledni_rezervace` | `posledni_rezervace` | reservation feature |
| `dny_od_posledni_rezervace` | `dny_od_posledni_rezervace` | reservation recency |
| `pocet_rezervaci` | `pocet_rezervaci` | analytical reservation count |
| `pocet_uctu` | `pocet_uctu` | POS account/visit count |
| `celkova_utrata` | `celkova_utrata` | POS spend |
| `pocet_emailu` | `pocet_emailu` | Mailkit sends |
| `pocet_email_click` | `pocet_email_click` | human Mailkit clicks |
| `email_click_rate` | `email_click_rate` | clicks / sends |
| `email_marketing_allowed` | `email_marketing_allowed` | suppression flag |
| `email_suppression_reason` | `email_suppression_reason` | suppression reason |

The user can manually add any other mart column to the export in the Streamlit multiselect.

## 11. Audit Back To Source

For many records, lineage back to file/row is possible through:

```text
mart_customer_marketing.id_zakaznika
  -> features_customer_current.customer_id
  -> core_* tables by customer_id
  -> stg_* tables by file_id/source_row_number/batch_id
  -> import_files.original_file_name
```

Examples:

Reservation source trace:

```sql
SELECT
    r.customer_id,
    r.reservation_date,
    r.restaurant_name,
    r.file_id,
    r.source_row_number,
    f.original_file_name
FROM core_reservations r
LEFT JOIN import_files f ON r.file_id = f.file_id
WHERE r.customer_id = '3108';
```

POS source trace:

```sql
SELECT
    i.customer_id,
    i.order_date,
    i.item_name,
    i.amount,
    i.file_id,
    i.source_row_number,
    f.original_file_name
FROM core_order_items i
LEFT JOIN import_files f ON i.file_id = f.file_id
WHERE i.customer_id = '3108';
```

Mailkit source trace:

```sql
SELECT
    s.customer_id,
    s.message_date,
    s.campaign_name,
    s.file_id,
    s.source_row_number,
    f.original_file_name
FROM core_email_sends s
LEFT JOIN import_files f ON s.file_id = f.file_id
WHERE s.customer_id = '3108';
```

## 12. Current Quality Notes

### Confirmed / implemented

- `objednavky.csv` is excluded from current active POS staging.
- `objednavky_2.csv` is the active historical POS source.
- `Ano` / `Yes` from Apetee old club fields are normalized to `club_old`.
- `Self-checked Member` is preserved as `self checked member` and classified as club.
- POS `SourceKey`/`CenterKey` maps known restaurant IDs.
- POS `DinnerLunchKey` maps known lunch/dinner values.
- `botread` and `botclick` are not counted as human read/click.
- Mail suppression flag is available in mart.

### Still open / business confirmation needed

- Final Apetee status meaning.
- Whether cancellation updates an existing Apetee reservation or creates a new row.
- Whether `NumberOfCovers` means real guest count.
- Whether `prumerna_utrata_na_osobu` should stay in UI/export.
- Which Septim customer segments should be excluded from marketing analytics.
- Whether large groups should be excluded or flagged.
- Whether additional POS source keys can appear beyond `121`, `1211`, `123`, `1231`.

## 13. Pipeline Entry Points

Main refresh:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh
```

Import one or more files before refresh:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.pipelines.run_local_refresh --import-file data\raw\rezervace_5.csv
```

Relevant implementation modules:

| Step | Module |
|---|---|
| file detection | `src/imports/file_detection.py` |
| validation | `src/imports/validation.py` |
| staging import | `src/imports/import_staging.py` |
| Apetee staging transform | `src/transformations/staging/reservations.py` |
| POS staging transform | `src/transformations/staging/orders.py` |
| Mailkit staging transform | `src/transformations/staging/mailkit.py` |
| core build | `src/transformations/core/build_core.py` |
| segment classification | `src/transformations/core/customer_segments.py` |
| feature build | `src/transformations/features/build_customer_features.py` |
| scoring | `src/modeling/score_customers_from_features.py` |
| mart build | `src/transformations/marts/build_marketing_mart.py` |
| Streamlit app | `app/app.py` |
