# Core Analytical Layer

The core analytical layer converts source-shaped staging tables into stable business entities.

Core tables should not depend on raw export column names. They should represent the business reality used by features, ML, segmentation, and the Streamlit marketing app.

## Current Core Tables

### `core_customers`

One row:

- One internal/anonymized customer.

Built from:

- `stg_reservations`
- `stg_orders`

Mailkit is not used to create customers. Mailkit remains available in `core_email_*` tables and enriches only customers that already exist from reservations or POS visits.

Current row count:

- 14,723

Important columns:

- `customer_id`
- `is_club_member`
- `club_segment`
- `customer_segment_type`
- `is_local_prospect`
- `club_status_source`
- `first_seen_at`
- `last_seen_at`

Important business rule:

- `PRIVATE` and `LOCAL` are not club membership segments.
- They are still relevant local/prospect customers.
- Therefore they should have `is_club_member = false` and `is_local_prospect = true`.

### `core_reservations`

One row:

- One reservation.

Built from:

- `stg_reservations`

Current row count:

- 18,968

### `core_orders`

One row:

- One POS account/order, aggregated from order item rows.

Built from:

- `stg_orders`

Current row count:

- 10,230

### `core_order_items`

One row:

- One POS order item/order line.

Built from:

- `stg_orders`

Current row count:

- 48,662

### `core_campaigns`

One row:

- One Mailkit campaign/send definition.

Built from:

- `stg_campaign_details`

Current row count:

- 3,422

Key rule:

- `campaign_id` is derived from `id_send` and is shared with Mailkit send, response, and bounce core tables.

### `core_email_sends`

One row:

- One Mailkit sent message/customer send row.

Built from:

- `stg_mailkit_sends`

Current row count:

- 491,558

### `core_email_responses`

One row:

- One Mailkit response event, for example open/click/read style events depending on the source export.

Built from:

- `stg_mailkit_responses`

Current row count:

- 421,425

Customer matching:

```text
direct           329,287
id_send_lookup    86,175
unmatched          5,963
```

Campaign matching:

- 415,077 of 421,425 response rows match a `core_campaigns` row.
- The remaining rows have response `id_send` values that are not present in the current campaign detail export.

### `core_email_bounces`

One row:

- One Mailkit bounce/delivery failure event.

Built from:

- `stg_mailkit_bounces`

Current row count:

- 1,598

Customer matching:

```text
direct           1,153
id_send_lookup     445
```

Campaign matching:

- 1,598 of 1,598 bounce rows match a `core_campaigns` row.

## Build Command

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.transformations.core.build_core
```

## Current Customer Classification Result

```text
unknown       10,595  is_club_member=false  is_local_prospect=false
club           3,897  is_club_member=true   is_local_prospect=false
private           83  is_club_member=false  is_local_prospect=true
other_known       79  is_club_member=false  is_local_prospect=false
local             69  is_club_member=false  is_local_prospect=true
```

`private` and `local` customers are not classified as club members.
