# Data Contracts

This document defines the expected shape of data at each architecture layer.

The current demo uses CSV files. The near-term target uses a local database, preferably DuckDB, with tables or views following the same logical contracts. A future SQL Server or cloud database should preserve these contracts as much as possible.

## Naming Conventions

Preferred target naming:

- Use English table names.
- Use snake_case column names.
- Use stable technical IDs.
- Keep source-system-specific names only in raw/staging layers.

Current code uses a mix of Czech and source-system names. Refactoring should gradually move toward stable internal names while preserving compatibility with the current app.

## Raw Layer Contracts

Raw layer contracts are intentionally loose because raw files come from external systems.

Required metadata for future ingestion:

| Column | Type | Description |
| --- | --- | --- |
| ingestion_id | string | Unique ingestion batch ID |
| source_system | string | Source system, for example `apetee`, `pos`, `mailkit` |
| source_file | string | Original file name or source batch identifier |
| ingested_at | timestamp | Time when data entered the pipeline |
| source_row_number | integer | Row number in the source extract |

In the current demo, these metadata columns do not exist yet.

## Import Metadata Contracts

These tables support the local standalone batch import workflow.

### `import_batches`

One row means:

- One user-triggered import action.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| batch_id | string | no | Unique import batch ID |
| created_at | timestamp | no | Batch creation time |
| created_by | string | yes | User name if available |
| status | string | no | Import status |
| source_system | string | no | `apetee`, `pos`, `mailkit`, or `mixed` |
| period_from | date | yes | Period start |
| period_to | date | yes | Period end |
| raw_row_count | integer | no | Raw rows uploaded |
| accepted_row_count | integer | no | Rows accepted |
| duplicate_row_count | integer | no | Duplicate rows detected |
| rejected_row_count | integer | no | Rows rejected |
| warning_count | integer | no | Validation warnings |
| error_count | integer | no | Validation errors |
| notes | string | yes | Optional notes |

### `import_files`

One row means:

- One file uploaded as part of an import batch.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| file_id | string | no | Unique file ID |
| batch_id | string | no | Parent batch ID |
| original_file_name | string | no | Uploaded file name |
| detected_file_type | string | yes | Detected source file type |
| source_system | string | yes | Source system |
| file_hash | string | no | File hash for repeated upload detection |
| row_count | integer | no | Parsed row count |
| parsed_at | timestamp | no | Parse time |
| status | string | no | File status |

### `import_rejected_rows`

One row means:

- One row rejected during import validation or matching.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| rejected_row_id | string | no | Unique rejected row ID |
| batch_id | string | no | Import batch ID |
| file_id | string | no | Import file ID |
| source_row_number | integer | yes | Row number in uploaded file |
| rejection_stage | string | no | schema/type/business/matching/deduplication |
| rejection_reason | string | no | Human-readable reason |
| raw_payload | string | yes | Serialized raw row if needed |

## Customer Identity Contracts

These tables support matching source-system customer IDs to internal customers.

Important privacy note:

- The analytical layers should use internal/anonymized `customer_id`.
- Contact data such as email addresses should be stored separately.
- Source exports may contain real emails or other personal identifiers.
- During import, those identifiers should be matched to `customer_id` through the identity layer.
- Marketing exports may join contact data only at the final campaign/export step.

### `customers`

One row means:

- One internal customer known to the analytical app.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| customer_id | string/integer | no | Internal customer ID |
| is_club_member | boolean | no | Club membership flag |
| club_segment | string | yes | Club segment/category |
| country | string | yes | Customer country if available |
| is_czech_resident | boolean | yes | Whether customer is considered Czech resident |
| is_marketing_eligible | boolean | no | Whether customer can be used in marketing exports |
| exclusion_reason | string | yes | Reason if not eligible |
| created_at | timestamp | no | Created time |
| updated_at | timestamp | no | Updated time |

### `customer_contacts`

One row means:

- One contact method for a customer.

This table may contain personal data and should be treated as restricted. The analytical app should not need this table for feature engineering or model scoring.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| contact_id | string | no | Unique contact record ID |
| customer_id | string/integer | no | Internal customer ID |
| email | string | yes | Email address |
| email_hash | string | yes | Hash used for matching without exposing the email |
| phone | string | yes | Phone number if available |
| can_email | boolean | no | Whether customer can be emailed |
| consent_status | string | yes | Consent/permission status |
| valid_from | timestamp | yes | Valid from |
| valid_to | timestamp | yes | Valid to |
| is_active | boolean | no | Active contact flag |

### `customer_source_ids`

One row means:

- One mapping between an internal customer and a source-system customer ID.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| customer_id | string/integer | no | Internal customer ID |
| source_system | string | no | Source system |
| source_customer_id | string | no | Customer ID in source system; may be email in some exports |
| source_identifier_type | string | yes | `customer_id`, `email`, `recipient_id`, etc. |
| source_identifier_hash | string | yes | Hash of source identifier for safer matching |
| first_seen_at | timestamp | yes | First time this mapping was observed |
| last_seen_at | timestamp | yes | Last time this mapping was observed |
| is_active | boolean | no | Active mapping flag |

### `customer_match_review`

One row means:

- One uncertain customer match that requires manual review.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| review_id | string | no | Review record ID |
| batch_id | string | no | Import batch that created the review item |
| source_system | string | no | Source system |
| source_customer_id | string | yes | Source customer ID |
| suggested_customer_id | string/integer | yes | Suggested internal customer |
| confidence | float | yes | Matching confidence if available |
| status | string | no | pending/resolved/rejected |
| reason | string | yes | Why review is needed |

## Staging Layer Contracts

Staging tables are cleaned but still source-oriented.

### `stg_reservations`

Current file:

- `data/processed/reservations_unified.csv`

One row means:

- One reservation record from Apetee/reservation exports.

Current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| datum | date | no | Reservation date |
| cas | time/string | yes | Reservation time |
| restaurace | string | yes | Restaurant name |
| id_zakaznika | integer | yes | Customer ID |
| osoby | integer | yes | Number of guests |
| stoly | string | yes | Table identifier(s) |
| segment | string | yes | Raw club/customer segment from source |

Target additions:

| Column | Type | Description |
| --- | --- | --- |
| reservation_source_id | string | Source reservation identifier if available |
| reservation_status | string | Reservation status if available |
| source_system | string | Source system |
| ingestion_id | string | Ingestion batch ID |

### `stg_orders`

Current file:

- `data/processed/orders_unified.csv`

One row means:

- One order item or order line from the POS system.

Current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| datum | date | no | Order date |
| id_zakaznika | integer | yes | Customer ID |
| ucet | integer | yes | Bill/account number |
| mesto | string | yes | City |
| source_key | integer | yes | Source/center key |
| polozka | string | yes | Item name |
| cenova_kategorie | integer | yes | Price category key |
| segment | string | yes | Raw customer/club segment |
| utrata | float | yes | Amount with VAT |
| obed_vecere | integer | yes | Lunch/dinner source flag |
| jazyk | string | yes | Language |
| NumberOfCovers | integer | yes | Number of covers |

Target additions:

| Column | Type | Description |
| --- | --- | --- |
| order_source_id | string | Source order/account identifier |
| order_item_source_id | string | Source line item identifier if available |
| restaurant_id | string | Internal restaurant ID |
| source_system | string | Source system |
| ingestion_id | string | Ingestion batch ID |

### `stg_mailkit_sends`

Current file:

- `data/processed/mailkit_unified.csv`

One row means:

- One Mailkit email send record.

Required current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| message_date | timestamp | yes | Message date |
| date_sent | timestamp | yes | Sent date |
| id_zakaznika | integer | yes | Customer ID |
| ID_send | string/integer | yes | Mailkit send ID |
| ID_email | string/integer | yes | Mailkit email ID |

Additional source columns may exist and should be preserved in staging.

### `stg_mailkit_responses`

Current file:

- `data/processed/mailkit_responses_unified.csv`

One row means:

- One Mailkit response event, such as open/click/unsubscribe depending on source value.

Important current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| date | timestamp | yes | Event timestamp |
| id_zakaznika | integer | no | Customer ID after lookup |
| type | string | yes | Response type |
| link_type | string | yes | Link type |
| campaign_name | string | yes | Campaign name |
| subject | string | yes | Email subject |
| ID_email | integer | yes | Mailkit email ID |
| ID_send | integer | yes | Mailkit send ID |
| ID_message | integer | yes | Mailkit message ID |
| ID_send_message | integer | yes | Send-message ID |
| link_text | string | yes | Link text |
| link_url | string | yes | Link URL |

### `stg_mailkit_bounces`

Current file:

- `data/processed/mailkit_bounce_responses_unified.csv`

One row means:

- One Mailkit bounce record.

Important current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| id_zakaznika | integer | no | Customer ID after lookup |
| ID_SEND | integer | yes | Mailkit send ID |
| ID_SEND_MESSAGE | integer | yes | Send-message ID |
| ID_EMAIL | integer | yes | Mailkit email ID |
| ID_MESSAGE | integer | yes | Mailkit message ID |
| RECIPIENT_STATUS | string | yes | Recipient status |
| BOUNCE_CAT | string | yes | Bounce category |
| STATUS | string | yes | Bounce status |
| CAMPAIGN_NAME | string | yes | Campaign name |
| SUBJECT | string | yes | Email subject |
| TEXT_STATUS | string | yes | Status text |

### `stg_campaign_details`

Current file:

- `data/processed/campaign_details_unified.csv`

One row means:

- One Mailkit campaign/send summary row.

Important current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| DATE | timestamp | yes | Campaign date/time |
| DATE2 | date | yes | Campaign date |
| ID_SEND | integer | yes | Mailkit send ID |
| CAMPAIGN_NAME | string | yes | Campaign name |
| SUBJECT | string | yes | Subject |
| SEND_COUNT | integer | yes | Sent count |
| DELIVERED_COUNT | integer | yes | Delivered count |
| READ_COUNT | integer | yes | Read count |
| CLICK_COUNT | integer | yes | Click count |
| CLICK_RATE | float | yes | Click rate |
| UNSUBSCRIBE | integer | yes | Unsubscribe count |
| SPAM_REPORT | integer | yes | Spam report count |

## Core Layer Contracts

Core tables are source-independent business entities built from staging tables.

### `core_customers`

One row means:

- One known analytical customer from Apetee reservations or Septim/POS visits.

Important population rule:

- Mailkit does not create customers in `core_customers`.
- Mailkit is kept as email activity/reference data and enriches only customers already present from Apetee or Septim/POS.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| customer_id | integer/string | no | Internal customer ID |
| is_club_member | boolean | no | Whether the customer is a club member |
| club_segment | string | yes | Club category/segment |
| customer_segment_type | string | no | `club`, `private`, `local`, `other_known`, or `unknown` |
| is_local_prospect | boolean | no | Whether this is a local/prospect non-club customer |
| club_status_source | string | yes | Source used to determine club status |
| first_seen_at | timestamp | yes | First known reservation/POS interaction |
| last_seen_at | timestamp | yes | Last known reservation/POS interaction |
| created_at | timestamp | no | Creation/refresh time |
| updated_at | timestamp | no | Last refresh time |

Important rule:

- `PRIVATE` and `LOCAL` are not club membership segments.
- They are classified as local/prospect non-club customers.

### `core_reservations`

One row means:

- One normalized reservation.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| reservation_id | string | no | Internal reservation ID |
| customer_id | integer/string | no | Customer ID |
| restaurant_name | string | yes | Restaurant name |
| reservation_datetime | timestamp | no | Reservation date/time |
| reservation_date | date | no | Reservation date |
| reservation_time | time | yes | Reservation time |
| party_size | integer | yes | Number of guests |
| reservation_status | string | yes | Source reservation status |
| raw_segment | string | yes | Source segment value |
| batch_id | string | yes | Import batch ID |
| file_id | string | yes | Import file ID |
| source_row_number | integer | yes | Source row number |
| created_at | timestamp | no | Creation/refresh time |

### `core_orders`

One row means:

- One bill/account/order.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| order_id | string | no | Internal order ID |
| customer_id | integer/string | yes | Customer ID |
| order_date | date | yes | Order date |
| account_number | string | yes | POS account/bill number |
| source_key | string | yes | POS source key |
| city | string | yes | City from POS export |
| covers | integer | yes | Number of covers |
| total_amount | float | yes | Total amount |
| language | string | yes | Customer/order language |
| raw_segment | string | yes | Source segment value |
| batch_id | string | yes | Import batch ID |
| created_at | timestamp | no | Creation/refresh time |

### `core_order_items`

One row means:

- One item on an order.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| order_item_id | string | no | Internal order item ID |
| order_id | string | no | Order ID |
| customer_id | integer/string | yes | Customer ID |
| item_name | string | yes | Original item name |
| item_category | string | yes | Standardized behavioral item category |
| amount | float | yes | Item amount |
| price_category | string | yes | POS price/category field |
| batch_id | string | yes | Import batch ID |
| file_id | string | yes | Import file ID |
| source_row_number | integer | yes | Source row number |
| created_at | timestamp | no | Creation/refresh time |

### `core_campaigns`

One row means:

- One Mailkit campaign/send definition.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| campaign_id | string | no | Stable campaign key derived from `id_send` |
| id_send | string | yes | Mailkit send ID |
| campaign_name | string | yes | Campaign name |
| subject | string | yes | Email subject |
| sender | string | yes | Sender |
| campaign_date | timestamp | yes | Campaign datetime |
| campaign_date_only | date | yes | Campaign date |
| send_count | integer | yes | Sent count |
| delivered_count | integer | yes | Delivered count |
| read_count | integer | yes | Read count |
| click_count | integer | yes | Click count |
| unsubscribe_count | integer | yes | Unsubscribe count |
| spam_report_count | integer | yes | Spam report count |

### `core_email_sends`

One row means:

- One Mailkit sent message/customer send row.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| email_send_id | string | no | Internal send row ID |
| customer_id | integer/string | yes | Internal customer ID |
| campaign_id | string | yes | Stable campaign key |
| id_send | string | yes | Mailkit send ID |
| id_email | string | yes | Mailkit email ID |
| id_message | string | yes | Mailkit message ID |
| id_send_message | string | yes | Mailkit send-message ID |
| message_date | timestamp | yes | Message datetime |
| date_sent | timestamp | yes | Sent datetime |
| campaign_name | string | yes | Campaign name |
| subject | string | yes | Email subject |
| message_status | string | yes | Send/message status |
| country | string | yes | Country |
| city | string | yes | City |

### `core_email_responses`

One row means:

- One Mailkit response event.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| email_response_id | string | no | Internal response event ID |
| customer_id | integer/string | yes | Internal customer ID if matched |
| customer_match_method | string | no | `direct`, `id_send_lookup`, or `unmatched` |
| campaign_id | string | yes | Stable campaign key |
| id_send | string | yes | Mailkit send ID |
| id_email | string | yes | Mailkit email ID |
| event_type | string | yes | Source event type |
| event_date | timestamp | yes | Event datetime |
| campaign_name | string | yes | Campaign name |
| subject | string | yes | Email subject |
| link_type | string | yes | Link type |
| link_url | string | yes | Link URL |
| country | string | yes | Country |
| city | string | yes | City |

### `core_email_bounces`

One row means:

- One Mailkit bounce/delivery failure event.

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| email_bounce_id | string | no | Internal bounce event ID |
| customer_id | integer/string | yes | Internal customer ID if matched |
| customer_match_method | string | no | `direct` or `id_send_lookup` in current data |
| campaign_id | string | yes | Stable campaign key |
| id_send | string | yes | Mailkit send ID |
| id_send_message | string | yes | Mailkit send-message ID |
| id_email | string | yes | Mailkit email ID |
| recipient_status | string | yes | Recipient status |
| bounce_cat | string | yes | Bounce category |
| status | string | yes | Bounce status |
| campaign_name | string | yes | Campaign name |
| subject | string | yes | Email subject |
| text_status | string | yes | Text status |
| remote_mta | string | yes | Remote mail transfer agent |

## Feature Layer Contracts

### `features_customer_current`

One row means:

- One customer's current analytical feature snapshot.

Current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| customer_id | integer/string | no | Customer ID |
| feature_date | date | no | Latest business event date represented by the snapshot |
| is_club_member | boolean | no | Club status |
| club_segment | string | yes | Club segment |
| customer_segment_type | string | yes | `club`, `private`, `local`, `other_known`, or `unknown` |
| is_local_prospect | boolean | no | Whether this is a local/prospect non-club customer |
| first_seen_at | timestamp | yes | First known customer event |
| last_seen_at | timestamp | yes | Last known customer event |
| first_reservation_date | date | yes | First reservation date |
| last_reservation_date | date | yes | Last reservation date |
| days_since_last_reservation | integer | yes | Recency |
| reservation_count | integer | no | Total historical reservations |
| reservation_count_30d | integer | no | Reservations in last 30 days |
| reservation_count_90d | integer | no | Reservations in last 90 days |
| reservation_count_180d | integer | no | Reservations in last 180 days |
| reservation_count_365d | integer | no | Reservations in last 365 days |
| completed_reservation_count | integer | no | Completed/confirmed/paid reservations |
| cancelled_or_no_show_reservation_count | integer | no | Cancelled or no-show style reservations |
| total_party_size | integer | no | Sum of reservation party sizes |
| avg_party_size | float | yes | Average reservation party size |
| favorite_restaurant | string | yes | Most common restaurant |
| favorite_visit_time | string | yes | Most common visit time segment |
| first_order_date | date | yes | First POS order/account date |
| last_order_date | date | yes | Last POS order/account date |
| days_since_last_order | integer | yes | Order recency |
| order_count | integer | no | Number of POS orders/accounts |
| order_count_30d | integer | no | Orders in last 30 days |
| order_count_90d | integer | no | Orders in last 90 days |
| order_count_180d | integer | no | Orders in last 180 days |
| order_count_365d | integer | no | Orders in last 365 days |
| total_spend | float | no | Historical spend |
| avg_spend_per_order | float | yes | Average spend per order |
| total_covers | integer | no | Total covers from POS orders |
| avg_spend_per_cover | float | yes | Average spend per POS cover |
| order_item_count | integer | no | Number of ordered items |
| brunch_item_count | integer | no | Brunch item count |
| lunch_item_count | integer | no | Lunch item count |
| wine_item_count | integer | no | Wine item count |
| coffee_item_count | integer | no | Coffee item count |
| dessert_item_count | integer | no | Dessert item count |
| water_item_count | integer | no | Water item count |
| top_item_category | string | yes | Most common lightweight item category |
| email_send_count | integer | no | Historical email sends |
| email_campaign_count | integer | no | Number of campaigns |
| last_email_send_date | date | yes | Last email send date |
| email_response_count | integer | no | Number of email response events |
| email_read_count | integer | no | Read/preview event count |
| email_click_count | integer | no | Click event count |
| email_unsubscribe_count | integer | no | Unsubscribe event count |
| email_spam_report_count | integer | no | Spam report event count |
| email_bounce_count | integer | no | Number of bounces |
| last_email_response_date | date | yes | Last email response date |
| email_response_rate | float | yes | Response events divided by sends, capped to 0-1 |
| email_click_rate | float | yes | Click events divided by sends, capped to 0-1 |
| email_bounce_rate | float | yes | Bounces divided by sends, capped to 0-1 |
| generated_at | timestamp | no | Feature generation time |

Current implementation:

- `src/transformations/features/build_customer_features.py`

Build command:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.transformations.features.build_customer_features
```

Production scoring features should not depend on these target columns.

Future historical variant:

- `features_customer_daily`
- One row per customer per feature date.
- Useful for model training, backtesting, and trend analysis.

## ML Output Contracts

### `ml_customer_churn_scores`

Current table:

- `ml_customer_churn_scores`

Current implementation:

- `src/modeling/score_customers_from_features.py`

Current model files:

- `models/churn_model_club_random_forest.joblib`
- `models/churn_model_nonclub_random_forest.joblib`

One row means:

- One scored customer.

Important current columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| id_zakaznika | integer | no | Customer ID |
| model_pouzity | string | no | `club` or `nonclub` |
| pravdepodobnost_navratu | float | no | Predicted probability of return |
| churn_risk | float | no | `1 - pravdepodobnost_navratu` |
| churn_segment | string | no | Low/medium/high risk label |
| je_v_klubu | string | no | `ano` or `ne` |
| score_date | date | Date of score |
| model_version | string | Version of model used |
| loaded_at | timestamp | Scoring load timestamp |

Current note:

- Scoring uses existing trained model files.
- Model training is not part of the regular refresh pipeline.
- Current scoring includes a compatibility adapter from `features_customer_current` to the legacy model input columns.

## Marketing Mart Contract

### `mart_customer_marketing`

Current table:

- `mart_customer_marketing`

Current implementation:

- `src/transformations/marts/build_marketing_mart.py`

One row means:

- One customer available for dashboard filtering and campaign audience selection.

Current important columns:

| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| id_zakaznika | integer | no | Customer ID |
| model_pouzity | string | no | Model used |
| churn_risk | float | no | Churn risk |
| pravdepodobnost_navratu | float | no | Return probability |
| churn_segment | string | no | Risk segment |
| priorita_kontaktu | string | no | Contact priority |
| kampanovy_segment | string | no | Campaign segment |
| podsegment_kampane | string | no | Campaign subsegment |
| tema_kampane | string | no | Campaign topic |
| emailovy_uhel | string | no | Suggested email angle |
| doporučena_akce | string | no | Recommended action |
| personalizacni_duvod | string | no | Personalization reason |
| je_v_klubu | string | no | Club flag |
| segment | string | yes | Club segment |
| oblibena_restaurace | string | yes | Favorite restaurant |
| oblibeny_casovy_usek | string | yes | Favorite visit time |
| posledni_rezervace | date | yes | Last reservation date |
| dny_od_posledni_rezervace | integer | yes | Days since last reservation |
| pocet_rezervaci | integer | no | Reservation count |
| celkova_utrata | float | yes | Total spend |

Important current rule:

- `je_v_klubu` is derived from `features_customer_current.is_club_member`.
- This means corrected core/features club logic overrides the legacy score-file club flag for marketing display.
- `PRIVATE` and `LOCAL` customers remain `je_v_klubu = ne`.

Build command:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.transformations.marts.build_marketing_mart
```

Target additions:

| Column | Type | Description |
| --- | --- | --- |
| customer_id | integer/string | English alias for `id_zakaznika` |
| score_date | date | Date of score |
| model_version | string | Model version |
| behavioral_segment | string | Customer behavior segment |
| risk_reason_codes | string/array | Reasons for churn risk |
| segment_reason_codes | string/array | Reasons for behavioral/campaign segment |
| can_email | boolean | Whether customer can be contacted |
| suppression_reason | string | Why customer should not be emailed |

## Validation Expectations

The following checks should become pipeline gates:

- Required columns exist.
- Customer IDs are not null in core/customer-facing tables.
- One customer appears once in the marketing mart per score date.
- Probabilities are between 0 and 1.
- `churn_risk + return_probability = 1`.
- Club status values are valid.
- Campaign recommendation fields are not empty.
- Row counts and unmapped-row counts are reported for every stage.
