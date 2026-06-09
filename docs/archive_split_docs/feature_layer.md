# Feature Layer

The feature layer converts core business entities into customer-level analytical attributes.

It is the bridge between:

- core normalized tables
- marketing marts
- future ML scoring and segmentation

The current implementation intentionally avoids retraining or changing ML models.

## Current Table

### `features_customer_current`

One row:

- One customer.
- One current analytical snapshot.

Built from:

- `core_customers`
- `core_reservations`
- `core_orders`
- `core_order_items`
- `core_email_sends`
- `core_email_responses`
- `core_email_bounces`

Current row count:

- 14,723

The row count matches `core_customers`.

Mailkit-only IDs are intentionally excluded. Mailkit is used only to enrich customers who already exist from Apetee reservations or Septim/POS visits.

## Feature Date

`feature_date` is derived from the latest event date available in the core layer.

Current value:

- 2026-04-29

This is not the processing date. It represents the newest business event currently present in the local analytical database.

## Feature Groups

### Customer Identity And Segment Features

Examples:

- `is_club_member`
- `club_segment`
- `customer_segment_type`
- `is_local_prospect`
- `first_seen_at`
- `last_seen_at`

Important rule:

- `PRIVATE` and `LOCAL` customers are not club members.
- They are marked as local/prospect non-club customers.

### Reservation Features

Examples:

- `first_reservation_date`
- `last_reservation_date`
- `days_since_last_reservation`
- `reservation_request_count`
- `reservation_count`
- `reservation_count_30d`
- `reservation_count_90d`
- `reservation_count_180d`
- `reservation_count_365d`
- `waitlist_reservation_count`
- `completed_reservation_count`
- `cancelled_or_no_show_reservation_count`
- `total_party_size`
- `avg_party_size`
- `favorite_restaurant`
- `favorite_visit_time`

Current reservation counting rule:

- `reservation_request_count` counts all Apetee reservation rows.
- `waitlist_reservation_count` counts waitlist rows such as `Čekací listina`.
- `cancelled_or_no_show_reservation_count` counts cancelled/no-show rows.
- `reservation_count` excludes waitlist and cancelled/no-show rows.
- `first_reservation_date`, `last_reservation_date`, recency windows, favorite restaurant, favorite visit time, party size, and average party size are based on the same analytical reservation set as `reservation_count`.

This prevents waitlist rows from inflating the main reservation frequency and churn/recency features.

### Order And Spend Features

Examples:

- `first_order_date`
- `last_order_date`
- `days_since_last_order`
- `order_count`
- `order_count_30d`
- `order_count_90d`
- `order_count_180d`
- `order_count_365d`
- `total_spend`
- `avg_spend_per_order`
- `total_covers`
- `avg_spend_per_cover`

### Order Item Features

Examples:

- `order_item_count`
- `brunch_item_count`
- `lunch_item_count`
- `wine_item_count`
- `coffee_item_count`
- `dessert_item_count`
- `water_item_count`
- `top_item_category`

Current item categories are lightweight business rules based on item names.

This is good enough for the demo/local analytics layer, but in a mature version the item category mapping should become a maintained reference table.

### Email Engagement Features

Examples:

- `email_send_count`
- `email_campaign_count`
- `last_email_send_date`
- `email_response_count`
- `email_read_count`
- `email_click_count`
- `email_unsubscribe_count`
- `email_spam_report_count`
- `email_bounce_count`
- `last_email_response_date`
- `email_response_rate`
- `email_click_rate`
- `email_bounce_rate`

Rate columns are capped to the 0-1 range.

The raw count columns preserve the full number of Mailkit events.

`botread` and `botclick` are not treated as human engagement in the feature layer. They can remain available in raw/staging data for audit, but customer engagement metrics should be based on human read/preview/click events.

## Build Command

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.transformations.features.build_customer_features
```

## Current Validation Result

```text
core_customers: 14,723
features_customer_current: 14,723
duplicate_customer_ids: 0
```

Activity coverage:

```text
customers_with_analytical_reservations: 12,146
customers_with_reservation_rows:        13,409
customers_with_orders:                   3,182
customers_with_email_sends:              9,815
customers_with_email_responses:          5,551
total_spend:                        55,649,339.00
```

## Current Limitations

- Item categorization is rule-based and should later be moved into a maintained mapping table.
- Email response counts are event counts, not unique campaign-level interactions.
- Feature layer currently stores one current snapshot, not historical daily snapshots.
- ML target columns are intentionally not included here.
