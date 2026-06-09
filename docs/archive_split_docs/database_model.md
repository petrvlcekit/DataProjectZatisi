# DuckDB Database Model

This document describes the current local DuckDB analytical database model.

The physical database file is:

```text
data/warehouse/zatisi_analytics.duckdb
```

The schema is defined in:

```text
src/database/schema.py
```

Important note:

- Primary keys are defined on many tables.
- Most relationships are currently logical relationships, not enforced DuckDB foreign keys.
- The model should be read as the intended analytical model and pipeline contract.

## 1. Database Layers

```text
DuckDB local analytical warehouse
|
+-- Import metadata and validation
|
+-- Customer identity / contact support
|
+-- Staging layer
|
+-- Core / clean analytical layer
|
+-- Feature layer
|
+-- ML scoring output
|
+-- Marketing mart
```

## 2. Table Inventory

| Layer | Tables | Purpose |
| --- | --- | --- |
| Import metadata | `import_batches`, `import_files`, `import_rejected_rows`, `import_validation_results` | Audit trail of imports, files, warnings, errors, rejected rows |
| Customer identity/contact support | `customers`, `customer_contacts`, `customer_source_ids`, `customer_match_review` | Future customer identity, contact, consent, and matching layer |
| Staging | `stg_reservations`, `stg_orders`, `stg_mailkit_sends`, `stg_mailkit_responses`, `stg_mailkit_bounces`, `stg_campaign_details` | Source-normalized imported data |
| Core / clean analytical | `core_customers`, `core_reservations`, `core_orders`, `core_order_items`, `core_campaigns`, `core_email_sends`, `core_email_responses`, `core_email_bounces` | Stable business entities |
| Feature | `features_customer_current` | Customer-level analytical aggregates |
| ML scoring | `ml_customer_churn_scores` | Current churn predictions |
| Marketing mart | `mart_customer_marketing` | Final UI-facing customer table |

## 3. High-Level ER Model

```mermaid
erDiagram
    import_batches ||--o{ import_files : contains
    import_batches ||--o{ import_validation_results : has
    import_files ||--o{ import_validation_results : has
    import_batches ||--o{ import_rejected_rows : has
    import_files ||--o{ import_rejected_rows : has

    import_batches ||--o{ stg_reservations : loads
    import_batches ||--o{ stg_orders : loads
    import_batches ||--o{ stg_mailkit_sends : loads
    import_batches ||--o{ stg_mailkit_responses : loads
    import_batches ||--o{ stg_mailkit_bounces : loads
    import_batches ||--o{ stg_campaign_details : loads

    core_customers ||--o{ core_reservations : has
    core_customers ||--o{ core_orders : has
    core_orders ||--o{ core_order_items : contains
    core_customers ||--o{ core_email_sends : receives
    core_customers ||--o{ core_email_responses : triggers
    core_customers ||--o{ core_email_bounces : has
    core_campaigns ||--o{ core_email_sends : sends
    core_campaigns ||--o{ core_email_responses : receives
    core_campaigns ||--o{ core_email_bounces : bounces

    core_customers ||--|| features_customer_current : aggregates_to
    features_customer_current ||--|| ml_customer_churn_scores : scores
    features_customer_current ||--|| mart_customer_marketing : feeds
    ml_customer_churn_scores ||--|| mart_customer_marketing : enriches

    customers ||--o{ customer_contacts : has
    customers ||--o{ customer_source_ids : maps_to
    customer_match_review }o--|| import_batches : created_by
```

## 4. Import Metadata Layer

### `import_batches`

One row = one user-triggered import/preview action.

Primary key:

- `batch_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `batch_id` | `VARCHAR` | Unique import batch ID |
| `created_at` | `TIMESTAMP` | Batch creation time |
| `created_by` | `VARCHAR` | User/process that created the batch |
| `status` | `VARCHAR` | Preview/import status |
| `source_system` | `VARCHAR` | `apetee`, `pos`, `mailkit`, `mixed`, or `unknown` |
| `period_from` | `DATE` | Minimum business date in the imported batch |
| `period_to` | `DATE` | Maximum business date in the imported batch |
| `raw_row_count` | `INTEGER` | Uploaded/source rows |
| `accepted_row_count` | `INTEGER` | Accepted rows |
| `duplicate_row_count` | `INTEGER` | Duplicate rows/files detected |
| `rejected_row_count` | `INTEGER` | Rejected rows |
| `warning_count` | `INTEGER` | Validation warnings |
| `error_count` | `INTEGER` | Validation errors |
| `notes` | `VARCHAR` | Free-form import notes |

### `import_files`

One row = one uploaded/imported file.

Primary key:

- `file_id`

Logical relationships:

- `batch_id` -> `import_batches.batch_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `file_id` | `VARCHAR` | Unique file ID |
| `batch_id` | `VARCHAR` | Parent import batch |
| `original_file_name` | `VARCHAR` | File path/name as imported |
| `detected_file_type` | `VARCHAR` | Detected schema type |
| `source_system` | `VARCHAR` | Source system |
| `file_hash` | `VARCHAR` | SHA256 hash for duplicate file detection |
| `row_count` | `INTEGER` | File row count |
| `parsed_at` | `TIMESTAMP` | Parse/import time |
| `status` | `VARCHAR` | File status |

### `import_validation_results`

One row = one validation warning/error.

Primary key:

- `validation_id`

Logical relationships:

- `batch_id` -> `import_batches.batch_id`
- `file_id` -> `import_files.file_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `validation_id` | `VARCHAR` | Unique validation message ID |
| `batch_id` | `VARCHAR` | Related batch |
| `file_id` | `VARCHAR` | Related file, if applicable |
| `severity` | `VARCHAR` | `warning` or `error` |
| `validation_stage` | `VARCHAR` | Stage that produced the message |
| `message` | `VARCHAR` | Human-readable validation message |
| `created_at` | `TIMESTAMP` | Message creation time |

### `import_rejected_rows`

One row = one rejected source row.

Primary key:

- `rejected_row_id`

Logical relationships:

- `batch_id` -> `import_batches.batch_id`
- `file_id` -> `import_files.file_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `rejected_row_id` | `VARCHAR` | Unique rejected-row ID |
| `batch_id` | `VARCHAR` | Related batch |
| `file_id` | `VARCHAR` | Related file |
| `source_row_number` | `INTEGER` | Row number in source file |
| `rejection_stage` | `VARCHAR` | Stage where row was rejected |
| `rejection_reason` | `VARCHAR` | Human-readable reason |
| `raw_payload` | `VARCHAR` | Serialized raw row if stored |

## 5. Customer Identity / Contact Support Layer

These tables exist for future identity, contact, and consent handling. They are not yet the main analytical source of truth.

### `customers`

One row = one internal customer in the identity/contact layer.

Primary key:

- `customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `customer_id` | `VARCHAR` | Internal customer ID |
| `is_club_member` | `BOOLEAN` | Club membership flag |
| `club_segment` | `VARCHAR` | Club category/level |
| `country` | `VARCHAR` | Customer country |
| `is_czech_resident` | `BOOLEAN` | Czech resident eligibility flag |
| `is_marketing_eligible` | `BOOLEAN` | Marketing eligibility flag |
| `exclusion_reason` | `VARCHAR` | Reason for exclusion |
| `created_at` | `TIMESTAMP` | Created time |
| `updated_at` | `TIMESTAMP` | Updated time |

### `customer_contacts`

One row = one contact method for a customer.

Primary key:

- `contact_id`

Logical relationships:

- `customer_id` -> `customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `contact_id` | `VARCHAR` | Unique contact ID |
| `customer_id` | `VARCHAR` | Internal customer ID |
| `email` | `VARCHAR` | Email address, PII |
| `email_hash` | `VARCHAR` | Email hash for safer matching |
| `phone` | `VARCHAR` | Phone number, PII |
| `can_email` | `BOOLEAN` | Whether customer can be emailed |
| `consent_status` | `VARCHAR` | Consent/subscription status |
| `valid_from` | `TIMESTAMP` | Contact validity start |
| `valid_to` | `TIMESTAMP` | Contact validity end |
| `is_active` | `BOOLEAN` | Active contact flag |

### `customer_source_ids`

One row = one mapping between internal customer and source-system identifier.

Primary key:

- `(source_system, source_customer_id)`

Logical relationships:

- `customer_id` -> `customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `customer_id` | `VARCHAR` | Internal customer ID |
| `source_system` | `VARCHAR` | Source system |
| `source_customer_id` | `VARCHAR` | Customer identifier in source system |
| `source_identifier_type` | `VARCHAR` | Identifier type, e.g. customer_id/email |
| `source_identifier_hash` | `VARCHAR` | Hash for safer matching |
| `first_seen_at` | `TIMESTAMP` | First observed time |
| `last_seen_at` | `TIMESTAMP` | Last observed time |
| `is_active` | `BOOLEAN` | Active mapping flag |

### `customer_match_review`

One row = one uncertain customer match to be reviewed.

Primary key:

- `review_id`

Logical relationships:

- `batch_id` -> `import_batches.batch_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `review_id` | `VARCHAR` | Review record ID |
| `batch_id` | `VARCHAR` | Import batch that created the review |
| `source_system` | `VARCHAR` | Source system |
| `source_customer_id` | `VARCHAR` | Source customer identifier |
| `suggested_customer_id` | `VARCHAR` | Suggested internal customer ID |
| `confidence` | `DOUBLE` | Match confidence |
| `status` | `VARCHAR` | Review status |
| `reason` | `VARCHAR` | Why review is needed |

## 6. Staging Layer

Staging tables are source-normalized and preserve one row per source-level record.

All staging tables contain import lineage:

- `batch_id`
- `file_id`
- `source_file_hash`
- `source_row_number`
- `loaded_at`
- `row_hash`

### `stg_reservations`

One row = one Apetee reservation source row.

Primary key:

- `row_hash`

Logical relationships:

- `batch_id` -> `import_batches.batch_id`
- `file_id` -> `import_files.file_id`
- `id_zakaznika` -> later `core_customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `datum` | `DATE` | Reservation date |
| `cas` | `VARCHAR` | Reservation time |
| `restaurace` | `VARCHAR` | Restaurant name |
| `id_zakaznika` | `VARCHAR` | Customer ID from source |
| `osoby` | `INTEGER` | Number of guests |
| `stoly` | `VARCHAR` | Table identifier |
| `segment` | `VARCHAR` | Raw customer/club segment |
| `status` | `VARCHAR` | Reservation status |
| `jazyk` | `VARCHAR` | Customer language |

### `stg_orders`

One row = one SEPTIM POS ordered item line.

Primary key:

- `row_hash`

Logical relationships:

- `batch_id` -> `import_batches.batch_id`
- `file_id` -> `import_files.file_id`
- `id_zakaznika` -> later `core_customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `datum` | `DATE` | POS order/account date |
| `id_zakaznika` | `VARCHAR` | Customer ID from source |
| `ucet` | `VARCHAR` | POS account/visit number |
| `mesto` | `VARCHAR` | Customer city |
| `source_key` | `VARCHAR` | POS restaurant/source key |
| `polozka` | `VARCHAR` | Ordered item description |
| `cenova_kategorie` | `VARCHAR` | Price category |
| `segment` | `VARCHAR` | Raw customer/club segment |
| `utrata` | `DOUBLE` | Item amount including VAT |
| `obed_vecere` | `VARCHAR` | Lunch/dinner key |
| `jazyk` | `VARCHAR` | Customer language |
| `number_of_covers` | `INTEGER` | Covers/guests on account |

### `stg_mailkit_sends`

One row = one Mailkit sent message/customer send row.

Primary key:

- `row_hash`

Important logical keys:

- `id_send`
- `id_send_message`
- `id_email`
- `id_message`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `message_date` | `TIMESTAMP` | Mailkit message timestamp |
| `date_sent` | `TIMESTAMP` | Send timestamp |
| `email_date` | `TIMESTAMP` | Email date from export |
| `id_zakaznika` | `VARCHAR` | Customer ID |
| `id_send` | `VARCHAR` | Campaign/send ID |
| `id_email` | `VARCHAR` | Email ID |
| `id_message` | `VARCHAR` | Message ID |
| `id_send_message` | `VARCHAR` | Sent-message/recipient-level ID |
| `campaign_name` | `VARCHAR` | Campaign name |
| `subject` | `VARCHAR` | Email subject |
| `message_status` | `VARCHAR` | Send/message status |
| `s_country`, `s_city`, `country`, `city` | `VARCHAR` | Location fields from export |

### `stg_mailkit_responses`

One row = one Mailkit response event.

Primary key:

- `row_hash`

Important logical keys:

- `id_log`
- `id_send_message`
- `id_send`
- `id_email`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `event_date` | `TIMESTAMP` | Response event timestamp |
| `id_zakaznika` | `VARCHAR` | Customer ID if present in export |
| `event_type` | `VARCHAR` | Response type, e.g. read/click/unsubscribe |
| `link_type` | `VARCHAR` | Link type |
| `campaign_name` | `VARCHAR` | Campaign name |
| `subject` | `VARCHAR` | Email subject |
| `id_send` | `VARCHAR` | Campaign/send ID |
| `id_email` | `VARCHAR` | Email ID |
| `id_message` | `VARCHAR` | Message ID |
| `id_send_message` | `VARCHAR` | Sent-message/recipient-level ID |
| `id_url` | `VARCHAR` | URL ID |
| `id_log` | `VARCHAR` | Event/log ID |
| `link_text` | `VARCHAR` | Link text |
| `link_url` | `VARCHAR` | Link URL |
| `country`, `city` | `VARCHAR` | Event location fields |

### `stg_mailkit_bounces`

One row = one Mailkit bounce/undelivered event.

Primary key:

- `row_hash`

Important logical keys:

- `id_undelivered_log`
- `id_send_message`
- `id_send`
- `id_email`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `id_zakaznika` | `VARCHAR` | Customer ID if present in export |
| `id_send` | `VARCHAR` | Campaign/send ID |
| `id_send_message` | `VARCHAR` | Sent-message/recipient-level ID |
| `id_email` | `VARCHAR` | Email ID |
| `id_message` | `VARCHAR` | Message ID |
| `id_undelivered_log` | `VARCHAR` | Bounce log ID |
| `recipient_status` | `VARCHAR` | Recipient delivery status |
| `bounce_cat` | `VARCHAR` | Bounce category |
| `status` | `VARCHAR` | Mail status |
| `campaign_name` | `VARCHAR` | Campaign name |
| `subject` | `VARCHAR` | Email subject |
| `text_status` | `VARCHAR` | SMTP/status text |
| `remote_mta` | `VARCHAR` | Remote mail server |

### `stg_campaign_details`

One row = one Mailkit campaign/send summary row.

Primary key:

- `row_hash`

Important logical key:

- `id_send`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `campaign_date` | `TIMESTAMP` | Campaign timestamp |
| `campaign_date_only` | `DATE` | Campaign date |
| `id_send` | `VARCHAR` | Campaign/send ID |
| `campaign_name` | `VARCHAR` | Campaign name |
| `subject` | `VARCHAR` | Subject |
| `sender` | `VARCHAR` | Sender |
| `send_count` | `INTEGER` | Sent count |
| `delivered_count` | `INTEGER` | Delivered count |
| `read_count`, `read_count_u` | `INTEGER` | Total/unique reads |
| `click_count`, `click_count_u` | `INTEGER` | Total/unique clicks |
| `click_rate`, `click_rate2` | `DOUBLE` | Click rates from Mailkit |
| `unsubscribe_count` | `INTEGER` | Unsubscribe count |
| `spam_report_count` | `INTEGER` | Spam-report count |

## 7. Core / Clean Analytical Layer

The core layer converts source-shaped staging data into stable business entities.

### Core ER Model

```mermaid
erDiagram
    core_customers ||--o{ core_reservations : customer_id
    core_customers ||--o{ core_orders : customer_id
    core_orders ||--o{ core_order_items : order_id
    core_customers ||--o{ core_email_sends : customer_id
    core_customers ||--o{ core_email_responses : customer_id
    core_customers ||--o{ core_email_bounces : customer_id
    core_campaigns ||--o{ core_email_sends : campaign_id
    core_campaigns ||--o{ core_email_responses : campaign_id
    core_campaigns ||--o{ core_email_bounces : campaign_id
```

### `core_customers`

One row = one internal/anonymized customer in the analytical model.

Population rule:

- `core_customers` is created from Apetee reservations and Septim/POS visits only.
- Mailkit IDs do not create customer rows. Mailkit tables are enrichment/reference tables and may contain customer IDs that are not present in `core_customers`.

Primary key:

- `customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `customer_id` | `VARCHAR` | Internal customer ID |
| `is_club_member` | `BOOLEAN` | Corrected club membership flag |
| `club_segment` | `VARCHAR` | Club/customer segment |
| `customer_segment_type` | `VARCHAR` | Classified segment type |
| `is_local_prospect` | `BOOLEAN` | Local/private non-club prospect flag |
| `club_status_source` | `VARCHAR` | How club status was derived |
| `first_seen_at` | `TIMESTAMP` | First observed reservation/POS activity |
| `last_seen_at` | `TIMESTAMP` | Last observed reservation/POS activity |
| `created_at`, `updated_at` | `TIMESTAMP` | Technical timestamps |

### `core_reservations`

One row = one reservation.

Primary key:

- `reservation_id`

Logical relationships:

- `customer_id` -> `core_customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `reservation_id` | `VARCHAR` | Internal reservation ID |
| `customer_id` | `VARCHAR` | Customer ID |
| `restaurant_name` | `VARCHAR` | Restaurant |
| `reservation_datetime` | `TIMESTAMP` | Reservation timestamp |
| `reservation_date` | `DATE` | Reservation date |
| `reservation_time` | `VARCHAR` | Reservation time |
| `party_size` | `INTEGER` | Number of guests |
| `reservation_status` | `VARCHAR` | Reservation status |
| `raw_segment` | `VARCHAR` | Raw customer segment |
| `batch_id`, `file_id`, `source_row_number` | mixed | Import lineage |
| `created_at` | `TIMESTAMP` | Build timestamp |

### `core_orders`

One row = one POS account/order.

Primary key:

- `order_id`

Logical relationships:

- `customer_id` -> `core_customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `order_id` | `VARCHAR` | Internal order/account ID |
| `customer_id` | `VARCHAR` | Customer ID |
| `order_date` | `DATE` | Order/account date |
| `account_number` | `VARCHAR` | POS account number |
| `source_key` | `VARCHAR` | POS restaurant/source key |
| `city` | `VARCHAR` | Customer city |
| `language` | `VARCHAR` | Customer language |
| `covers` | `INTEGER` | Covers/guests |
| `total_amount` | `DOUBLE` | Total order/account amount |
| `raw_segment` | `VARCHAR` | Raw customer segment |
| `batch_id` | `VARCHAR` | Import batch |
| `created_at` | `TIMESTAMP` | Build timestamp |

### `core_order_items`

One row = one POS item line.

Primary key:

- `order_item_id`

Logical relationships:

- `order_id` -> `core_orders.order_id`
- `customer_id` -> `core_customers.customer_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `order_item_id` | `VARCHAR` | Internal item-line ID |
| `order_id` | `VARCHAR` | Parent order/account ID |
| `customer_id` | `VARCHAR` | Customer ID |
| `order_date` | `DATE` | Order date |
| `item_name` | `VARCHAR` | Item description |
| `item_category` | `VARCHAR` | Item category, currently mostly empty/core placeholder |
| `amount` | `DOUBLE` | Item amount |
| `price_category` | `VARCHAR` | POS price category |
| `batch_id`, `file_id`, `source_row_number` | mixed | Import lineage |
| `created_at` | `TIMESTAMP` | Build timestamp |

### `core_campaigns`

One row = one Mailkit campaign/send definition.

Primary key:

- `campaign_id`

Important logical key:

- `id_send`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `campaign_id` | `VARCHAR` | Internal campaign ID derived from `id_send` |
| `id_send` | `VARCHAR` | Mailkit send/campaign ID |
| `campaign_name` | `VARCHAR` | Campaign name |
| `subject` | `VARCHAR` | Email subject |
| `sender` | `VARCHAR` | Sender |
| `campaign_date` | `TIMESTAMP` | Campaign timestamp |
| `campaign_date_only` | `DATE` | Campaign date |
| `send_count`, `delivered_count` | `INTEGER` | Campaign volume metrics |
| `read_count`, `click_count` | `INTEGER` | Engagement metrics |
| `unsubscribe_count`, `spam_report_count` | `INTEGER` | Negative response metrics |
| `batch_id`, `file_id`, `source_row_number` | mixed | Import lineage |
| `created_at` | `TIMESTAMP` | Build timestamp |

### `core_email_sends`

One row = one sent Mailkit message/customer send.

Primary key:

- `email_send_id`

Logical relationships:

- `customer_id` -> `core_customers.customer_id` when the Mailkit ID belongs to a reservation/POS customer; otherwise it remains Mailkit-only reference data
- `campaign_id` -> `core_campaigns.campaign_id`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `email_send_id` | `VARCHAR` | Internal sent-message row ID |
| `customer_id` | `VARCHAR` | Customer ID |
| `campaign_id` | `VARCHAR` | Campaign ID |
| `id_send`, `id_email`, `id_message`, `id_send_message` | `VARCHAR` | Mailkit IDs |
| `message_date`, `date_sent` | `TIMESTAMP` | Send dates |
| `campaign_name`, `subject` | `VARCHAR` | Campaign descriptors |
| `message_status` | `VARCHAR` | Delivery/send status |
| `country`, `city` | `VARCHAR` | Location fields |
| `batch_id`, `file_id`, `source_row_number` | mixed | Import lineage |
| `created_at` | `TIMESTAMP` | Build timestamp |

### `core_email_responses`

One row = one Mailkit response event.

Primary key:

- `email_response_id`

Logical relationships:

- `customer_id` -> `core_customers.customer_id`
- `campaign_id` -> `core_campaigns.campaign_id`

Note: response rows can contain Mailkit-only customer IDs. Those rows stay in the email core table but do not create customers or mart rows.

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `email_response_id` | `VARCHAR` | Internal response-event ID |
| `customer_id` | `VARCHAR` | Matched customer ID |
| `customer_match_method` | `VARCHAR` | `direct`, lookup, or unmatched method |
| `campaign_id` | `VARCHAR` | Campaign ID |
| `id_send`, `id_email`, `id_message`, `id_send_message` | `VARCHAR` | Mailkit IDs |
| `event_type` | `VARCHAR` | Event type, e.g. read/click/unsubscribe |
| `event_date` | `TIMESTAMP` | Event timestamp |
| `campaign_name`, `subject` | `VARCHAR` | Campaign descriptors |
| `link_type`, `link_url` | `VARCHAR` | Click/link info |
| `country`, `city` | `VARCHAR` | Event location |
| `batch_id`, `file_id`, `source_row_number` | mixed | Import lineage |
| `created_at` | `TIMESTAMP` | Build timestamp |

### `core_email_bounces`

One row = one Mailkit bounce/delivery failure.

Primary key:

- `email_bounce_id`

Logical relationships:

- `customer_id` -> `core_customers.customer_id`
- `campaign_id` -> `core_campaigns.campaign_id`

Note: bounce rows can contain Mailkit-only customer IDs. Those rows stay in the email core table but do not create customers or mart rows.

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `email_bounce_id` | `VARCHAR` | Internal bounce ID |
| `customer_id` | `VARCHAR` | Matched customer ID |
| `customer_match_method` | `VARCHAR` | `direct`, lookup, or unmatched method |
| `campaign_id` | `VARCHAR` | Campaign ID |
| `id_send`, `id_send_message`, `id_email`, `id_message` | `VARCHAR` | Mailkit IDs |
| `recipient_status` | `VARCHAR` | Recipient status |
| `bounce_cat` | `VARCHAR` | Bounce category |
| `status` | `VARCHAR` | Mail status |
| `campaign_name`, `subject` | `VARCHAR` | Campaign descriptors |
| `text_status` | `VARCHAR` | SMTP/status text |
| `remote_mta` | `VARCHAR` | Remote mail server |
| `batch_id`, `file_id`, `source_row_number` | mixed | Import lineage |
| `created_at` | `TIMESTAMP` | Build timestamp |

## 8. Feature Layer

### `features_customer_current`

One row = one customer-level feature snapshot for the current database state.

Primary key:

- `customer_id`

Logical relationships:

- `customer_id` -> `core_customers.customer_id`

Main feature groups:

| Group | Columns |
| --- | --- |
| Customer identity/segment | `customer_id`, `is_club_member`, `club_segment`, `customer_segment_type`, `is_local_prospect`, `first_seen_at`, `last_seen_at` |
| Reservation recency/frequency | `first_reservation_date`, `last_reservation_date`, `days_since_last_reservation`, `reservation_request_count`, `reservation_count`, `reservation_count_30d`, `reservation_count_90d`, `reservation_count_180d`, `reservation_count_365d`, `waitlist_reservation_count`, `completed_reservation_count`, `cancelled_or_no_show_reservation_count` |
| Reservation behavior | `total_party_size`, `avg_party_size`, `favorite_restaurant`, `favorite_visit_time` |
| Order recency/frequency/spend | `first_order_date`, `last_order_date`, `days_since_last_order`, `order_count`, `order_count_30d`, `order_count_90d`, `order_count_180d`, `order_count_365d`, `total_spend`, `avg_spend_per_order`, `total_covers`, `avg_spend_per_cover` |
| Item preferences | `order_item_count`, `brunch_item_count`, `lunch_item_count`, `wine_item_count`, `coffee_item_count`, `dessert_item_count`, `water_item_count`, `top_item_category` |
| Email engagement | `email_send_count`, `email_campaign_count`, `last_email_send_date`, `email_response_count`, `email_read_count`, `email_click_count`, `email_unsubscribe_count`, `email_spam_report_count`, `email_bounce_count`, `last_email_response_date`, `email_response_rate`, `email_click_rate`, `email_bounce_rate` |
| Snapshot metadata | `feature_date`, `generated_at` |

## 9. ML Scoring Layer

### `ml_customer_churn_scores`

One row = one current churn score per customer.

Primary key:

- `id_zakaznika`

Logical relationships:

- `id_zakaznika` -> `features_customer_current.customer_id`
- `id_zakaznika` -> `mart_customer_marketing.id_zakaznika`

Columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `id_zakaznika` | `VARCHAR` | Customer ID |
| `model_pouzity` | `VARCHAR` | Model used |
| `churn_risk` | `DOUBLE` | Churn risk |
| `pravdepodobnost_navratu` | `DOUBLE` | Return probability |
| `churn_segment` | `VARCHAR` | Risk segment |
| `je_v_klubu` | `VARCHAR` | Club flag from scoring output |
| `score_date` | `DATE` | Score date |
| `model_version` | `VARCHAR` | Model/scoring version |
| `loaded_at` | `TIMESTAMP` | Score load timestamp |

## 10. Marketing Mart Layer

### `mart_customer_marketing`

One row = one customer exposed to the Streamlit marketing app.

Primary key:

- `id_zakaznika`

Built from:

- `features_customer_current`
- `ml_customer_churn_scores`

Main column groups:

| Group | Columns |
| --- | --- |
| Customer / model ID | `id_zakaznika`, `model_pouzity`, `feature_date`, `loaded_at` |
| Churn scoring | `churn_risk`, `pravdepodobnost_navratu`, `churn_segment` |
| Marketing recommendation | `priorita_kontaktu`, `kampanovy_segment`, `podsegment_kampane`, `tema_kampane`, `emailovy_uhel`, `doporucena_akce`, `personalizacni_duvod` |
| Customer segment | `je_v_klubu`, `segment`, `customer_segment_type`, `is_local_prospect` |
| Reservation display metrics | `oblibena_restaurace`, `oblibeny_casovy_usek`, `posledni_rezervace`, `dny_od_posledni_rezervace`, `pocet_rezervacnich_pozadavku`, `pocet_rezervaci`, `pocet_rezervaci_30d`, `pocet_rezervaci_90d`, `pocet_rezervaci_180d`, `pocet_rezervaci_365d`, `cekaci_listina_rezervace`, `dokoncene_rezervace`, `zrusene_nebo_nedorazil`, `celkovy_pocet_osob`, `prumerna_velikost_skupiny` |
| Order/spend display metrics | `prvni_objednavka`, `posledni_objednavka`, `dny_od_posledni_objednavky`, `pocet_uctu`, `pocet_uctu_90d`, `celkova_utrata`, `prumerna_utrata_na_ucet`, `prumerna_utrata_na_osobu` |
| Item preference display metrics | `pocet_objednanych_polozek`, `brunch_polozky`, `lunch_polozky`, `vino_polozky`, `kava_polozky`, `dezert_polozky`, `voda_polozky`, `nejcastejsi_kategorie_polozky` |
| Email display metrics | `pocet_emailu`, `pocet_kampani`, `posledni_email`, `pocet_email_reakci`, `pocet_email_read`, `pocet_email_click`, `pocet_email_unsubscribe`, `pocet_email_spam_report`, `pocet_bounce`, `posledni_email_reakce`, `email_response_rate`, `email_click_rate`, `email_bounce_rate` |

## 11. Current Relationship Notes And Gaps

### Relationships Are Logical

Most relationships are currently not enforced as database foreign keys. The pipeline assumes them through shared IDs:

- `batch_id`
- `file_id`
- `customer_id` / `id_zakaznika`
- `order_id`
- `campaign_id`
- Mailkit IDs such as `id_send`, `id_send_message`, `id_email`

### Core Is Not Yet A Full Star Schema

The core layer is a clean analytical layer, but it is not yet a formal dimensional warehouse.

Future target could introduce:

- `dim_customer`
- `dim_restaurant`
- `dim_campaign`
- `fact_reservation`
- `fact_order`
- `fact_order_item`
- `fact_email_event`

### Identity And Consent Are Placeholder Layers

The tables `customers`, `customer_contacts`, `customer_source_ids`, and `customer_match_review` exist for future identity/contact work.

The current analytical flow mostly uses `core_customers` and the anonymized/internal customer IDs already present in source data.

### Marketing Mart Is UI Contract

The Streamlit app should depend on `mart_customer_marketing`, not on staging/core tables directly.

This keeps the UI stable when source exports, transformations, or model logic change.
