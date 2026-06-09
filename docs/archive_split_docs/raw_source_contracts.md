# Raw Source Contracts

This document describes expected raw source-system exports before they are transformed into staging tables.

Purpose:

- Make source data expectations explicit.
- Separate business meaning from implementation details.
- Document data quality rules before changing code.
- Keep a shared reference for future imports and discussions with the source-system owners.

Current assumption for this phase:

- Raw files contain a valid internal/anonymized customer ID.
- Personal identifiers such as email, name, phone are not required for current development.
- Contact/identity handling will be solved later.

## SEPTIM POS Orders

Source system:

- SEPTIM cash register / POS system.

Business meaning:

- One raw row represents one ordered item line on a customer account/visit.
- Multiple identical rows can be legitimate if the customer ordered the same item more than once.
- Therefore identical-looking item rows must not automatically be treated as erroneous duplicates.

Current staging target:

- `stg_orders`

Current core targets:

- `core_orders`
- `core_order_items`

### Raw File Variants

Known current variants:

| Variant | Source key column | Segment column |
| --- | --- | --- |
| Redundant current file `objednavky.csv` | `SourceKey` | `Name` |
| Current development source `objednavky_2.csv` | `CenterKey` | `Segment` |

The import layer should treat `SourceKey` and `CenterKey` as source-system branch/location identifiers.

The import layer should treat `Name` and `Segment` as the same business field: customer segment / club category.

Current development decision:

- Use only `objednavky_2.csv` for the current historical POS build.
- `objednavky.csv` is redundant because its period is covered by `objednavky_2.csv`.
- `objednavky_2.csv` is already cleaned from zero-price item rows that represented menu/package components.

### Data Dictionary

| Raw column | Required | Current staging column | Meaning | Notes |
| --- | --- | --- | --- | --- |
| `ID_customer` | yes | `id_zakaznika` | Internal/anonymized customer ID | Main customer key for analytics. Replaces raw email in development data. |
| `CustomerKey` | no | currently ignored | SEPTIM customer key | Not stable across exports for the same customer. Must not be used as the main customer identity. Can be stored later as audit/source ID if useful. |
| `City` | no | `mesto` | Customer city/residence | Can be empty. Useful only as a weak descriptive attribute. |
| `RecordNumber` | yes | `ucet` | POS account/visit number | Consistent within an export period but can reset across years. Not globally unique alone. |
| `SourceKey` / `CenterKey` | warning | `source_key` | Source branch/restaurant key | Codes can differ between exports, for example `1211` vs `121`. Needs mapping to restaurant. |
| `RecipeDescription` | yes | `polozka` | Ordered item/product description | Used for item categories and behavioral preferences. |
| `Date` | yes | `datum` | Account/order date | Used for period validation, recency, order history. |
| `PriceCategoryKey` | no | `cenova_kategorie` | POS price/category key | Meaning is not yet fully known; can vary for same customer. Keep for audit/features if useful. |
| `Name` / `Segment` | warning | `segment` | Customer segment/category | Important for club membership and category level. Must be preserved. |
| `AmountWithVAT` | yes | `utrata` | Item amount including VAT | Some rows can be zero because the item is part of a menu/package. |
| `DinnerLunchKey` | no | `obed_vecere` | Lunch/dinner indicator | Current interpretation: `0 = obed`, `1 = vecere`. Needs confirmation. |
| `Language` | no | `jazyk` | Customer language | Can be empty. |
| `NumberOfCovers` | no | `number_of_covers` | Covers on account | Meaning should be confirmed with business/source owner. Do not assume it is true guest count yet. |

### Required Fields

Hard required:

- `ID_customer`
- `Date`
- `RecordNumber`
- `RecipeDescription`
- `AmountWithVAT`

Recommended / warning if missing:

- `Name` or `Segment`
- `SourceKey` or `CenterKey`
- `DinnerLunchKey`
- `NumberOfCovers`

Optional:

- `CustomerKey`
- `City`
- `PriceCategoryKey`
- `Language`

### Customer Identity Rule

Use:

```text
ID_customer -> id_zakaznika -> customer_id
```

Do not use:

```text
CustomerKey
```

as the main customer key, because it is not stable across exports.

If needed later, `CustomerKey` can be stored in an audit/source mapping table as a source-system identifier.

### Segment / Club Rule

`Name` / `Segment` is important and must be preserved.

It is used to derive:

- whether the customer is a club member
- club level/category
- non-club local/private/prospect status

Known business interpretation:

- explicit club markers such as lover, elite, gold, green, membership imply club membership
- `Ano` / `Yes` from old exports should be normalized to `club_old`
- `Self-checked Member` should be normalized to `self checked member`
- `PRIVATE` and `LOCAL` do not imply club membership
- private/local customers are still commercially relevant local/prospect customers

### Zero Amount Items

Rows with:

```text
AmountWithVAT = 0
```

can be valid. They often represent menu/package sub-items already included in a parent item.

Current recommended handling:

```text
staging:
  keep the row
  flag it as zero amount in data quality report

core/features:
  do not add zero rows to spend
  decide separately whether zero items should influence item preference features
```

Do not delete zero amount rows during raw/staging ingest.

Reason:

- staging should preserve source evidence
- zero rows can explain menu composition
- removing them too early makes audits harder

### Duplicate And Overlap Rules

Important business fact:

- Two identical item rows can represent two real ordered units.

Therefore:

- Do not deduplicate POS item rows purely because all visible item fields look identical.
- Do not treat repeated `RecipeDescription` + `AmountWithVAT` on the same account as an error.

Current safest deduplication approach:

1. File-level duplicate detection using SHA256 file hash.
2. Period overlap detection at batch level.
3. Avoid aggressive row-level business deduplication unless the source provides stable item IDs.

Current row-level `row_hash` can prevent exact re-import artifacts, but it should not be treated as a final business duplicate key.

### Period Continuity Rule

For regular monthly imports, batches should time-connect.

Suggested validation:

```text
new_import_min_date
new_import_max_date
previous_import_max_date
```

Expected normal case:

```text
new_import_min_date > previous_import_max_date
```

Acceptable with warning:

```text
new_import_min_date <= previous_import_max_date
```

This means source periods overlap. The app should warn the user before import.

Reason:

- monthly exports may accidentally include days already imported
- overlap can cause inflated order/spend features if not handled carefully

Suggested UI message:

```text
This POS file overlaps with already imported POS dates.
Check whether this is intentional before importing.
```

### RecordNumber Rule

`RecordNumber` is not globally unique.

Known issue:

- after several years or at a year boundary it can reset
- 2024 ended around high record numbers, 2025 starts again from lower numbers

Therefore:

Do not use only:

```text
RecordNumber
```

as an order key.

Use at minimum:

```text
Date
RecordNumber
SourceKey/CenterKey
ID_customer
```

for account grouping.

For item-level rows, retain source row occurrence/order unless a stable item ID is added by SEPTIM.

### SourceKey / Restaurant Mapping

Known issue:

- restaurant/source codes can vary between exports
- examples: `1211` vs `121`, `123` vs `1231`

Target approach:

Create a mapping table or config:

| source_system | source_key | restaurant_name |
| --- | --- | --- |
| `septim` | `121` | `V Zatisi` |
| `septim` | `1211` | `V Zatisi` |
| `septim` | `123` | `Mlynec` |
| `septim` | `1231` | `Mlynec` |

Rule:

- Any new unknown SEPTIM source key should be reported as an import warning until mapped.

### Data Quality Checks

Recommended checks for every POS import:

| Check | Severity | Description |
| --- | --- | --- |
| Missing `ID_customer` | error | Cannot connect row to customer. |
| Missing `Date` | error | Cannot place row in history. |
| Invalid `Date` | error | Cannot place row in history. |
| Missing `RecordNumber` | warning/error | Account grouping becomes unreliable. |
| Missing `RecipeDescription` | warning | Item behavior feature is weaker. |
| Invalid `AmountWithVAT` | error | Spend cannot be parsed. |
| `AmountWithVAT = 0` | warning/info | Valid but should be counted in DQ report. |
| Missing `Name`/`Segment` | warning | Club/customer type classification weaker. |
| Unknown segment value | warning | Should be reviewed and mapped. |
| Missing `SourceKey`/`CenterKey` | warning | Restaurant mapping weaker. |
| Unknown source key | warning | Restaurant cannot be mapped confidently. |
| Date overlap with previous POS import | warning | User should confirm overlap is intentional. |
| Large row count deviation from recent imports | warning | Possible incomplete/wrong export. |

### Open Questions

Questions for source/business owner:

1. Exact meaning of `NumberOfCovers`.
2. Exact meaning of `PriceCategoryKey`.
3. Whether any additional `SourceKey` / `CenterKey` restaurant codes can appear.
4. Whether SEPTIM can export a stable item-line ID.
5. Whether SEPTIM can export stable visit/account ID that does not reset.
6. Confirm `DinnerLunchKey`: `0 = lunch`, `1 = dinner`.
7. Confirm known segment values and their club membership meaning.

## APETEE Reservations

Source system:

- APETEE reservation system.

Business meaning:

- One raw row represents one reservation record.
- Reservations are the primary source for visit recency, visit frequency, favorite restaurant, favorite time, and reservation status behavior.
- Reservations are a critical input for churn features.

Current staging target:

- `stg_reservations`

Current core target:

- `core_reservations`

### Target Operational Format

This section describes the expected format for **new production imports**.

The project also supports older historical exports because the demo/backfill data came in several older formats. Those historical variants are not the preferred future contract.

Expected current raw columns:

```text
Restaurant
Date
Time
Guests
Status
Table
Segment
ID
```

Historical note:

- Older reservation exports sometimes contained only a club yes/no flag instead of a richer segment.
- Newer reservation exports contain `Segment`, which is preferred because it classifies club level and non-club categories more accurately.
- Historical yes/no club fields should be treated as legacy compatibility inputs, not as the target standard.

### Historical Variants Still Supported

Known historical/demo variants:

| Variant | Notes |
| --- | --- |
| `rezervace.csv` | Current preferred shape: `Restaurant`, `Date`, `Time`, `Guests`, `Status`, `Table`, `Segment`, `ID`. |
| `rezervace_2.csv` | Czech combined datetime, `Klub` yes/no, `Restaurace`, `ID_customer`. |
| `rezervace_3.csv` | Combined datetime, `Stav`, `Klub`, no restaurant in raw; restaurant default currently source-specific. |
| `rezervace_4.csv` | Minimal historical shape: combined datetime, guests, customer ID. |
| `rezervace_5.csv` | Minimal historical shape with language and customer ID key. |

Rule:

- Future production imports should follow the target operational format.
- Legacy formats may remain supported only for historical backfill/reprocessing.

### Data Dictionary

| Raw column | Required | Current staging column | Meaning | Notes |
| --- | --- | --- | --- | --- |
| `ID` | yes | `id_zakaznika` | Internal/anonymized customer ID | Main customer key for analytics. In real exports this replaces/stands in for email in this development phase. |
| `Restaurant` | yes | `restaurace` | Restaurant/branch name | Expected values include `V Zátiší` and `Mlýnec`. |
| `Date` | yes | `datum` | Reservation date | Date for which the reservation is booked. |
| `Time` | yes | `cas` | Reservation time | Used for favorite visit time and time-of-day features. |
| `Guests` | yes | `osoby` | Number of guests | Can be `0`; should be flagged and reviewed. |
| `Status` | yes | `status` | Reservation status | Needs business mapping to completed/confirmed/waitlist/no-show/cancelled. |
| `Table` | no | `stoly` | Assigned table/room | Useful for audit; not a stable reservation ID. Can be empty. |
| `Segment` | warning | `segment` | Customer segment / club category | Important for club level, private/local/prospect status. Preferred over older yes/no club flag. |

### Required Fields

Hard required:

- `ID`
- `Restaurant`
- `Date`
- `Time`
- `Guests`
- `Status`

Recommended / warning if missing:

- `Segment`
- `Table`

Optional in future:

- language
- source reservation ID, if APETEE can provide one
- created/updated timestamp, if APETEE can provide one

### Customer Identity Rule

Use:

```text
ID -> id_zakaznika -> customer_id
```

If future raw exports contain email, name, surname, or phone:

- do not use those fields directly in analytical tables
- map them through the identity/contact layer
- keep analytics based on `customer_id`

### Segment / Club Rule

`Segment` is preferred and should be preserved.

It is used to derive:

- `is_club_member`
- `club_segment`
- `customer_segment_type`
- `is_local_prospect`

Historical `Klub = Ano/Yes` is weaker:

- it can mark only yes/no membership
- it does not preserve club tier/category
- it should not replace richer `Segment` when `Segment` is available

Known business interpretation:

- explicit club markers such as lover, elite, gold, green, membership imply club membership
- `PRIVATE` and `LOCAL` do not imply club membership
- private/local customers are non-club local/prospect customers

### Guests Rule

`Guests` can sometimes be `0`.

Recommended handling:

```text
staging:
  keep the row
  flag Guests <= 0 in data quality report

core/features:
  keep reservation event if status says it is valid/relevant
  exclude Guests <= 0 from average party size calculations
```

Do not delete `Guests = 0` rows during raw/staging ingest.

Reason:

- the reservation event can still be useful for customer recency/frequency
- party-size metrics should not be distorted by impossible guest counts

### Status Rule

`Status` must be preserved as raw text and mapped to an analytical normalized status.

Current observed statuses:

```text
completed
confirmed
seated
Zaplaceno
Potvrzeno
Čekací listina
Nedorazil
```

Target normalized status mapping:

| Raw status examples | Normalized status | Suggested analytical meaning |
| --- | --- | --- |
| `completed`, `seated`, `Zaplaceno` | `completed` | Customer most likely visited / paid. |
| `confirmed`, `Potvrzeno` | `confirmed` | Reservation confirmed but may not prove actual visit. |
| `Čekací listina` | `waitlist` | Waitlist; should not count as completed visit. |
| `Nedorazil` | `no_show` | No-show; should not count as completed visit. |
| cancelled/canceled/zrušeno variants if present | `cancelled` | Cancelled; should not count as completed visit. |
| unknown value | `unknown` | Preserve and review. |

Important open business decision:

- Decide whether `confirmed` should count as visit history or only as planned reservation.

For churn/recency, safest target is:

```text
completed visit recency:
  completed/seated/Zaplaceno only

reservation activity recency:
  completed + confirmed + possibly other non-waitlist statuses
```

The app should keep both concepts separate if possible.

### Duplicate And Overlap Rules

For future monthly imports, period continuity is the primary control.

Suggested validation:

```text
new_import_min_date
new_import_max_date
previous_apetee_import_max_date
```

Expected normal case:

```text
new_import_min_date > previous_apetee_import_max_date
```

Acceptable with warning:

```text
new_import_min_date <= previous_apetee_import_max_date
```

This means the import overlaps already loaded reservation dates.

Reason:

- reservation exports may include an overlapping date window
- the same reservation may appear again with an updated status
- double counting reservation rows would distort churn/recency/frequency

### Reservation Business Key

If APETEE provides a stable reservation ID in the future, use it.

Without a stable reservation ID, proposed business key:

```text
ID
Restaurant
Date
Time
Table
```

Do not include `Status` in the primary reservation identity key if the goal is to update the same reservation's status over time.

Reason:

- a reservation can move from `confirmed` to `completed`
- including status in the identity would create two reservations instead of one updated reservation state

For current append-only staging:

- keep all imported rows for audit
- core layer should deduplicate/choose latest version if overlapping imports are allowed

### Restaurant Rule

Expected current values:

```text
V Zátiší
Mlýnec
```

Validation:

- Missing restaurant = error for target operational format.
- Unknown restaurant = warning until mapped/confirmed.

Historical note:

- Some legacy files did not contain restaurant.
- Current code uses source-specific defaults for those historical files.
- That defaulting should be treated as legacy backfill logic, not target production behavior.

### Data Quality Checks

Recommended checks for every APETEE import:

| Check | Severity | Description |
| --- | --- | --- |
| Missing `ID` | error | Cannot connect reservation to customer. |
| Missing `Restaurant` | error | Cannot assign reservation to restaurant in target format. |
| Unknown restaurant | warning | Restaurant should be mapped/confirmed. |
| Missing `Date` | error | Cannot place reservation in history. |
| Invalid `Date` | error | Cannot place reservation in history. |
| Missing `Time` | warning/error | Time-of-day features become unreliable. |
| Invalid `Time` | warning/error | Time-of-day features become unreliable. |
| Missing `Guests` | warning | Party-size features weaker. |
| `Guests <= 0` | warning | Keep row but exclude from average party-size calculations. |
| Missing `Status` | warning/error | Reservation meaning unclear. |
| Unknown `Status` | warning | Needs mapping to normalized status. |
| Missing `Segment` | warning | Club/customer type classification weaker. |
| Unknown `Segment` | warning | Segment mapping should be reviewed. |
| Date overlap with previous APETEE import | warning | User should confirm overlap is intentional. |
| Large row count deviation from recent imports | warning | Possible incomplete/wrong export. |

### Open Questions

Questions for source/business owner:

1. Exact meaning of every APETEE `Status` value.
2. Whether `confirmed` should be counted as a visit or only as a reservation.
3. Whether APETEE can export a stable reservation ID.
4. Whether APETEE can export reservation created/updated timestamps.
5. Whether `Table` is stable enough to help identify a reservation.
6. Full list of expected `Segment` values and their business interpretation.

## Mailkit

Source system:

- Mailkit email marketing system.

Business meaning:

- Mailkit data describes customer email exposure and reactions.
- The most important analytical questions are:
  - Does the customer receive emails?
  - Does the customer read/click/react to emails?
  - When was the last email sent?
  - Is the customer being contacted too often?
  - Did a campaign send precede a later restaurant visit?

Mailkit data should be treated as event data with mixed reliability.

Not every column has high analytical value.

### Current Mailkit Raw Files

Current raw file groups:

| File group | Staging target | Meaning |
| --- | --- | --- |
| Mailkit sends | `stg_mailkit_sends` | One row per sent email/customer send message. |
| Mailkit responses | `stg_mailkit_responses` | One row per tracked response event, such as read/click/unsubscribe. |
| Mailkit bounces | `stg_mailkit_bounces` | One row per undelivered/bounced email. |
| Campaign details | `stg_campaign_details` | One row per campaign/send summary. |

Known current variants:

- sends can use `id_customer` or `ID_customer`
- responses can have `id_customer` or no customer ID
- bounces can have `id_customer` or no customer ID
- campaign details are campaign-level and do not contain customer ID

### Mailkit Sends Data Dictionary

One raw row:

- One sent email/customer message.

Important raw columns:

| Raw column | Required | Current staging column | Meaning | Notes |
| --- | --- | --- | --- | --- |
| `id_customer` / `ID_customer` | yes | `id_zakaznika` | Internal/anonymized customer ID | Main customer key for customer-level email features. |
| `ID_send` | yes | `id_send` | Mailkit send/campaign execution ID | Used to join sends, responses, bounces, and campaign details. |
| `ID_email` | warning | `id_email` | Email/recipient-level identifier | Useful for event joining and dedupe. Can be missing in some rows. |
| `ID_message` | warning | `id_message` | Message/template/campaign message ID | Useful for grouping. |
| `ID_send_message` | warning | `id_send_message` | Specific sent message row ID | Often unique per sent email. Strong candidate for send-level identity. |
| `message_date` | yes | `message_date` | Message event date/time | Used for last email sent and send timing. |
| `date_sent` | warning | `date_sent` | Sent date/time | Should generally align with message date. |
| `email_date` | no | `email_date` | Additional email date | Lower priority if `message_date`/`date_sent` exist. |
| `campaign_name` | warning | `campaign_name` | Campaign name | Useful for marketing analysis. |
| `subject` | warning | `subject` | Email subject | Useful for campaign interpretation and export/review. |
| `message_status` | yes | `message_status` | Send status | Current values include `sent`, `failed`. |
| `country`, `city`, `s_country`, `s_city` | no | location fields | Location fields | Often sparse/noisy; weak analytical value for current use case. |

Recommended analytical use:

- Count emails sent.
- Count campaigns received.
- Determine last email date.
- Exclude or separately track `message_status = failed`.
- Use send timing to prevent over-mailing.

Current important send metrics:

```text
email_send_count
email_campaign_count
last_email_send_date
```

### Mailkit Responses Data Dictionary

One raw row:

- One tracked response event.

Important raw columns:

| Raw column | Required | Current staging column | Meaning | Notes |
| --- | --- | --- | --- | --- |
| `date` | yes | `event_date` | Event timestamp | Used for response timing and recency. |
| `id_customer` | warning | `id_zakaznika` | Customer ID when available | Some response files do not include it. |
| `type` | yes | `event_type` | Response event type | Main engagement signal, but can contain noisy/broken values. |
| `ID_send` | warning | `id_send` | Send/campaign ID | Used to match to sends/campaign details. |
| `ID_email` | warning | `id_email` | Email/recipient identifier | Useful for matching and dedupe. |
| `ID_message` | warning | `id_message` | Message ID | Useful for campaign grouping. |
| `ID_send_message` | warning | `id_send_message` | Sent-message ID | Strong candidate for matching response to send if present. |
| `ID_log` | warning | `id_log` | Mailkit event log ID | Candidate event identity. |
| `campaign_name` | no | `campaign_name` | Campaign name | Useful for interpretation. |
| `subject` | no | `subject` | Email subject | Useful for interpretation. |
| `link_type`, `link_url`, `link_text` | no | link fields | Click-related link data | Useful mainly for click event analysis. |
| browser/device/location fields | no | browser/location fields | Technical context | Sparse/noisy; low priority for current analytics. |

Important current issue:

- Some response files do not include customer ID.
- Some `type` values are not valid event types and appear to be shifted/noisy field values.

Customer matching rule:

1. Use direct `id_customer` if present.
2. Otherwise match through Mailkit send data using `ID_send` / `ID_send_message` / `ID_email` where possible.
3. Keep unmatched response rows in staging for audit.
4. Exclude unmatched rows from customer-level features.

### Response Event Type Classification

Observed useful event types:

```text
read
botread
click
botclick
preview
unsubscribe
timeout-unsubscribe
spam_report
```

Recommended normalized categories:

| Raw event type | Normalized category | Analytical meaning |
| --- | --- | --- |
| `read` | `read` | Positive engagement signal. |
| `click` | `click` | Strong positive engagement signal. |
| `preview` | `preview` | Weak/medium engagement signal. |
| `botread` | `bot_read` | Automated or suspicious read; track separately. |
| `botclick` | `bot_click` | Automated or suspicious click; track separately. |
| `unsubscribe` | `unsubscribe` | Negative engagement / suppression candidate. |
| `timeout-unsubscribe` | `unsubscribe` | Negative engagement / suppression candidate. |
| `spam_report` | `spam_report` | Strong negative signal / suppression candidate. |
| null/unknown/noisy values | `unknown` | Keep in staging, exclude from positive engagement. |

Recommendation:

- Do not treat `botread` and `botclick` as equal to human engagement.
- Track them separately.
- For a conservative engagement score, prioritize `read`, `click`, and possibly `preview`.

Current feature limitation:

- Current feature layer counts reads/clicks and includes bot events in some read/click aggregates.
- Future feature refinement should split human and bot engagement.

### Campaign Influence / Attribution

Mailkit can support analysis of whether a campaign may have influenced a later restaurant visit.

Target analytical concept:

```text
email send date
  -> customer visits restaurant within attribution window
```

Suggested attribution windows:

- 7 days
- 14 days
- 30 days

Possible future features:

```text
visits_after_email_7d
visits_after_email_14d
visits_after_email_30d
days_from_last_email_to_next_reservation
campaigns_before_visit_count
last_campaign_before_visit
```

Important caution:

- This is attribution/correlation, not causal proof.
- Customers who receive emails may already be more engaged.
- For stronger causal claims, marketing would need holdout/control groups.

### Anti-Spam / Contact Frequency Rules

Mailkit sends should support contact pressure controls.

Useful current metrics:

```text
last_email_send_date
email_send_count
email_campaign_count
email_send_count_7d
email_send_count_30d
days_since_last_email
```

Recommended business rule examples:

- Do not include customer in a new campaign if last email was sent very recently.
- Flag customers with unusually high email frequency.
- Exclude customers with recent unsubscribe or spam report.
- Treat repeated bounces as a contact quality problem.

Current implementation:

- Stores last email date and email counts.
- Does not yet enforce suppression/contact-frequency rules.

### Mailkit Bounces Data Dictionary

One raw row:

- One undelivered/bounced email event.

Important raw columns:

| Raw column | Required | Current staging column | Meaning | Notes |
| --- | --- | --- | --- | --- |
| `id_customer` | warning | `id_zakaznika` | Customer ID when available | Some bounce files may not include it. |
| `ID_SEND` | yes | `id_send` | Send/campaign ID | Used for campaign matching. |
| `ID_SEND_MESSGE` | warning | `id_send_message` | Sent-message ID | Source column appears misspelled in export. |
| `ID_EMAIL` | warning | `id_email` | Email/recipient identifier | Useful for matching. |
| `ID_MESSAGE` | warning | `id_message` | Message ID | Useful for grouping. |
| `ID_UNDELIVERED_LOG` | warning | `id_undelivered_log` | Bounce log ID | Candidate bounce identity. |
| `RECIPIENT_STATUS` | warning | `recipient_status` | Recipient status | Useful for delivery diagnostics. |
| `BOUNCE_CAT` | warning | `bounce_cat` | Bounce category | Important for contact quality. |
| `STATUS` | warning | `status` | Bounce status | Delivery status text/code. |
| `TEXT_STATUS` | no | `text_status` | Human-readable status | Useful for diagnostics. |
| `REMOTE_MTA` | no | `remote_mta` | Remote mail server | Diagnostic only. |

Recommended analytical use:

- Count bounces per customer.
- Track recent bounces.
- Feed future suppression/contact eligibility logic.

Do not use bounce rows as positive engagement.

### Campaign Details Data Dictionary

One raw row:

- One Mailkit campaign/send summary.

Important raw columns:

| Raw column | Required | Current staging column | Meaning |
| --- | --- | --- | --- |
| `ID_SEND` | yes | `id_send` | Campaign/send ID, joins to sends/responses/bounces. |
| `DATE` | yes | `campaign_date` | Campaign date/time. |
| `DATE2` | warning | `campaign_date_only` | Campaign date. |
| `SUBJECT` | warning | `subject` | Campaign subject. |
| `FROM` | no | `sender` | Sender. |
| `SEND_COUNT` | warning | `send_count` | Number of sent messages. |
| `DELIVERED_COUNT` | warning | `delivered_count` | Delivered messages. |
| `READ_COUNT` | warning | `read_count` | Reads at campaign level. |
| `CLICK_COUNT` | warning | `click_count` | Clicks at campaign level. |
| `UNSUBSCRIBE` | warning | `unsubscribe_count` | Unsubscribes. |
| `SPAM_REPORT` | warning | `spam_report_count` | Spam reports. |

Recommended analytical use:

- Campaign-level context.
- Validation against customer-level send/response rows.
- Campaign performance dashboard.

### Mailkit Data Quality Checks

Recommended checks for every Mailkit import:

| Check | Severity | Description |
| --- | --- | --- |
| Missing `ID_send` in sends | error | Cannot connect send to campaign. |
| Missing customer ID in sends | error/warning | Cannot build customer-level send features. |
| `message_status = failed` | info/warning | Track failed sends separately. |
| Missing send date | error | Cannot compute contact recency. |
| Missing `type` in responses | warning | Event meaning unclear. |
| Unknown response `type` | warning | Keep in staging, exclude from positive engagement. |
| Missing customer ID in responses | warning | Try lookup through send data. |
| Unmatched responses after lookup | warning | Exclude from customer features, keep for audit. |
| Missing `ID_log`/event identity in responses | warning | Event dedupe weaker. |
| Missing customer ID in bounces | warning | Try lookup through send data. |
| Unknown bounce category | warning | Contact quality logic weaker. |
| Missing campaign detail for `ID_send` | warning | Campaign context incomplete. |
| Date overlap with previous Mailkit import | warning | User should confirm overlap is intentional. |
| Large row count deviation from recent imports | warning | Possible incomplete/wrong export. |

### Mailkit Open Questions

Questions for source/business owner:

1. Exact meaning of `ID_send`, `ID_message`, `ID_email`, and `ID_send_message`.
2. Which ID is guaranteed unique for a sent customer email.
3. Which ID is guaranteed unique for a response event.
4. Whether `botread` and `botclick` should be excluded from engagement KPIs.
5. Which unsubscribe/spam/bounce categories should trigger suppression.
6. Whether Mailkit can export a stable customer ID in all response/bounce files.
7. Whether campaign type/category can be exported explicitly instead of inferred from campaign name/subject.
8. Whether marketing wants attribution windows of 7/14/30 days or another definition.
