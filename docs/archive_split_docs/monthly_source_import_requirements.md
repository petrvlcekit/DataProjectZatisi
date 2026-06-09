# Monthly Source Import Requirements

This document describes what monthly source-system CSV batches should look like for the current local import pipeline.

Expected monthly process:

```text
Start of month
  -> analyst exports previous-month data from Apetee, SEPTIM, and Mailkit
  -> analyst uploads CSV files in the Streamlit Import dat section
  -> app previews files, validates schemas, warns about quality/overlap
  -> analyst confirms import
  -> pipeline loads staging, rebuilds core, features, scores, and marketing mart
```

## 1. Important Current Limitation

The current importer does **not** yet load fully original source-system exports containing raw emails, names, phone numbers, and all source-specific extra columns.

It currently expects source CSV files that are already in the project-compatible shape:

- customer identity is already represented as `ID`, `ID_customer`, `id_customer`, or `ID_customer`
- direct PII such as email, first name, last name, and phone is not required by the importer
- unnecessary source columns may exist, but the required contract columns must be present

In other words:

```text
fully raw operational export
  -> currently still needs pre-processing/anonymization/mapping
  -> current app import-compatible CSV
  -> Streamlit import / DuckDB staging
```

Target future state:

```text
fully raw operational export
  -> app identity/contact preprocessing
  -> app business filtering
  -> app staging
```

That future state is not fully implemented yet.

## 2. Current Import Scripts

### File detection

```text
src/imports/file_detection.py
```

This detects which source schema a CSV matches.

### Preview and validation

```text
src/imports/validation.py
src/imports/period_validation.py
```

These check:

- required columns
- file hash duplicate
- row count
- date range
- period overlap with existing staging data
- selected business quality warnings

### Import into staging

```text
src/imports/import_staging.py
```

This reads CSV files and inserts them into staging tables.

### Full refresh pipeline

```text
src/pipelines/run_local_refresh.py
```

This optionally imports raw files and then rebuilds:

```text
core -> features -> ML scores -> marketing mart
```

### Source-specific staging transforms

```text
src/transformations/staging/reservations.py
src/transformations/staging/orders.py
src/transformations/staging/mailkit.py
src/transformations/staging/campaigns.py
```

These map supported CSV columns into staging tables.

## 3. Apetee Monthly Reservation CSV

### Preferred Current Format

The best supported current format is:

| Column | Required | Meaning |
| --- | --- | --- |
| `Restaurant` | yes | Restaurant name, e.g. V Zatisi / Mlynec |
| `Date` | yes | Reservation date |
| `Time` | yes | Reservation time |
| `Guests` | yes | Number of guests |
| `Status` | yes | Reservation status |
| `Table` | yes | Table/room identifier |
| `Segment` | yes | Customer/club segment |
| `ID` | yes | Internal/anonymized customer ID |

Date/time expectation in current code:

```text
Date + Time parsed as "%d.%m.%Y %H:%M:%S"
```

Example:

```text
Date: 01.05.2026
Time: 19:30:00
```

### Other Supported Historical Formats

The importer also recognizes older reservation formats:

| File type | Required columns |
| --- | --- |
| `apetee_reservations_v2` | `Datum`, `Osoby`, `Stoly`, `Status`, `Klub`, `Restaurace`, `ID_customer` |
| `apetee_reservations_v3` | `Datum a čas`, `Osoby`, `Stoly`, `Stav`, `Klub`, `ID_customer` |
| `apetee_reservations_v4` | `Datum a čas`, `Osoby`, `ID` |
| `apetee_reservations_v5` | `Datum a čas`, `Osoby`, `ID klíč`, `Jazyk` |

These are kept mainly for historical/demo compatibility. The preferred future monthly format should be the explicit `Restaurant`, `Date`, `Time`, `Guests`, `Status`, `Table`, `Segment`, `ID` format.

### What Current Code Does

Implemented in:

```text
src/transformations/staging/reservations.py
```

Current behavior:

- detects supported column layout
- parses reservation date/time
- maps customer ID to `id_zakaznika`
- maps guests to `osoby`
- preserves raw `Status`
- preserves raw `Segment`
- creates a staging `row_hash`

Target staging table:

```text
stg_reservations
```

### What Current Code Does Not Yet Fully Do

Current code does **not** yet automatically:

- remove foreign visitors based on phone/email/country
- remove cancelled/no-show statuses according to final business rules
- deduplicate reservations by stable business key
- handle real email/name/phone identity matching
- classify all reservation statuses into final normalized status groups

Some validation warnings already exist:

- missing customer ID
- invalid/empty date
- `Guests <= 0`
- missing status
- missing segment
- unknown restaurant
- date overlap with previous import

### Recommended Business Rules For Future Apetee Processing

These should become automated before production use:

| Rule | Suggested layer | Current status |
| --- | --- | --- |
| Exclude foreign visitors not relevant for Czech/local marketing | identity/business filter before core | not automated |
| Exclude cancelled reservations if they should not count as visits | core transformation or feature logic | partially preserved only |
| Keep no-show/cancelled as separate behavioral signal if useful | core/features | partially possible |
| Exclude or flag `Guests <= 0` | validation + feature logic | warning exists |
| Flag or exclude large-group reservations, e.g. `Guests >= 20` | business filter/core/features | not automated |
| Deduplicate same reservation across overlapping monthly exports | business dedupe layer | not automated |

Important design choice:

- staging should preserve source evidence
- business exclusions should be explicit and auditable
- excluded rows should ideally be counted/reported, not silently deleted

## 4. SEPTIM POS Monthly Order CSV

### Supported Format Variant 1

| Column | Required | Meaning |
| --- | --- | --- |
| `CustomerKey` | yes | SEPTIM customer key, not used as main identity |
| `City` | yes | Customer city |
| `RecordNumber` | yes | POS account/visit number |
| `SourceKey` | yes | Restaurant/source key |
| `RecipeDescription` | yes | Ordered item |
| `Date` | yes | Order/account date |
| `PriceCategoryKey` | yes | Price category |
| `Name` | yes | Segment/customer category |
| `AmountWithVAT` | yes | Item amount |
| `DinnerLunchKey` | yes | Lunch/dinner key |
| `Language` | yes | Customer language |
| `NumberOfCovers` | yes | Covers/guest count |
| `ID_customer` | yes | Internal/anonymized customer ID |

### Supported Format Variant 2

Same as variant 1, but:

```text
CenterKey instead of SourceKey
Segment instead of Name
```

### Date And Number Expectations

Current code expects:

```text
Date format: "%d.%m.%Y"
AmountWithVAT: numeric, comma decimal separator accepted
NumberOfCovers: integer-like, but business meaning is not confirmed
```

### What Current Code Does

Implemented in:

```text
src/transformations/staging/orders.py
```

Current behavior:

- detects `SourceKey` vs `CenterKey` for restaurant/source mapping
- uses `Segment` when present, otherwise `Name`; segment is not logically dependent on the source key column
- parses `Date`
- maps `ID_customer` to `id_zakaznika`
- maps item line to `polozka`
- parses `AmountWithVAT` to `utrata`
- parses `NumberOfCovers`, but it should not be treated as confirmed guest count until business confirms the meaning
- preserves raw segment
- creates a staging `row_hash`

Target staging table:

```text
stg_orders
```

### What Current Code Does Not Yet Fully Do

Current code does **not** yet automatically:

- remove corporate segments
- remove large-group visits, e.g. `NumberOfCovers >= 20`
- remove foreign/non-local customers
- deduplicate overlapping monthly POS exports by business key
- map restaurant source keys into a clean restaurant dimension beyond known values
- decide which zero-price rows affect item preference features

Current validation warnings already exist:

- date range
- unknown source keys
- missing customer ID
- missing segment
- invalid amount
- zero amount
- negative amount
- `NumberOfCovers <= 0`
- date overlap with previous import

Current development POS source decision:

- `objednavky.csv` is redundant and should not be imported for the current build.
- `objednavky.csv` covers 2025-01-02 to 2026-04-14.
- `objednavky_2.csv` covers 2024-01-01 to 2026-03-31 and is cleaned from zero-price menu/component rows.
- Use only `objednavky_2.csv` for the current historical POS load.

### Current Known Restaurant Source Mapping

Current accepted mapping:

| Source key | Restaurant |
| --- | --- |
| `121` | V Zatisi |
| `1211` | V Zatisi |
| `123` | Mlynec |
| `1231` | Mlynec |

Unknown keys should produce an import warning until mapped.

### Recommended Business Rules For Future SEPTIM Processing

| Rule | Suggested layer | Current status |
| --- | --- | --- |
| Exclude corporate visits/segments | business filter before core or in core | not automated |
| Exclude large-group visits, e.g. `NumberOfCovers >= 20` | business filter before core/features | not automated |
| Preserve item rows even when they look identical | staging/core items | current design supports this |
| Keep zero-price rows in staging | staging | current design supports this |
| Exclude zero-price rows from spend | core/features | effectively spend sum unaffected, but item preference needs final policy |
| Deduplicate overlapping monthly exports | business dedupe layer | not automated |

Important:

- identical item rows are not automatically duplicates
- a customer can order the same product twice
- row-level dedupe must not delete valid repeated item lines

## 5. Mailkit Monthly CSVs

Mailkit is currently less central for churn analytics. The app can load the Mailkit exports and use them for email engagement, contact pressure, unsubscribe/spam signals, and campaign attribution later.

### Mailkit Sends

Required columns:

| Column |
| --- |
| `message_date` |
| `date_sent` |
| `ID_message` |
| `ID_email` |
| `ID_send` |
| `ID_send_message` |
| `campaign_name` |
| `subject` |

Optional/customer columns:

| Column |
| --- |
| `id_customer` |
| `ID_customer` |
| `email_date` |
| `country` |
| `city` |

Current implementation actually expects additional columns while transforming:

```text
message_status
s_country
s_city
country
city
email_date
```

Therefore the practical current Mailkit sends export should include these columns too.

Target staging table:

```text
stg_mailkit_sends
```

### Mailkit Responses

Required columns:

| Column |
| --- |
| `type` |
| `link_type` |
| `ID_user_list` |
| `ID_send` |
| `ID_message` |
| `ID_url` |
| `ID_send_message` |
| `ID_log` |
| `date` |
| `ID_email` |

Optional:

| Column |
| --- |
| `id_customer` |
| `ID_customer` |
| `campaign_name` |
| `subject` |

Current implementation also expects:

```text
link_text
link_url
country
city
campaign_name
subject
```

Target staging table:

```text
stg_mailkit_responses
```

### Mailkit Bounces

Required columns:

| Column |
| --- |
| `ID_SEND_MESSGE` |
| `ID_UNDELIVERED_LOG` |
| `RECIPIENT_STATUS` |
| `CAMPAIGN_NAME` |
| `BOUNCE_CAT` |
| `ID_SEND` |
| `STATUS` |
| `SUBJECT` |
| `TEXT_STATUS` |
| `ID_EMAIL` |
| `ID_USER_LIST` |
| `ID_MESSAGE` |

Optional:

| Column |
| --- |
| `id_customer` |
| `ID_customer` |

Current implementation also expects:

```text
REMOTE_MTA
```

Target staging table:

```text
stg_mailkit_bounces
```

### Campaign Details

Required columns:

| Column |
| --- |
| `DELIVERED_COUNT` |
| `CLICK_RATE` |
| `FROM` |
| `CLICK_RATE2` |
| `DATE2` |
| `SUBJECT` |
| `UNSUBSCRIBE` |
| `READ_COUNT` |
| `CLICK_COUNT_U` |
| `SEND_COUNT` |
| `SPAM_REPORT` |
| `DATE` |
| `CLICK_COUNT` |
| `ID_SEND` |
| `READ_COUNT_U` |

Target staging table:

```text
stg_campaign_details
```

### Recommended Mailkit Business Handling

Current target:

- load and preserve Mailkit data
- use basic email engagement metrics
- track unsubscribe/spam/bounce signals
- do not over-invest in attribution until POS/Apetee quality is stable

Important future rules:

- `unsubscribe`, `timeout-unsubscribe`, and `spam_report` should feed a future `email_marketing_allowed` / suppression flag
- bot reads/clicks should be separated from human reads/clicks
- campaign influence on visits should be treated as attribution/correlation, not causal proof

## 6. Monthly Batch Quality Expectations

Every monthly batch should ideally satisfy:

| Check | Expected |
| --- | --- |
| Period | Files cover the previous calendar month |
| Overlap | No overlap with already imported period, unless intentional |
| Customer ID | Customer IDs are present and mapped |
| PII | No unnecessary PII in analytical import files unless identity/contact layer is implemented |
| Apetee status | Status values are understood and mapped |
| Apetee guests | `Guests` should be positive; large groups should be flagged/excluded according to policy |
| POS covers | `NumberOfCovers` should be positive; large groups should be flagged/excluded according to policy |
| POS segment | Corporate/non-target segments should be identified |
| Mailkit IDs | Message/campaign IDs should be present for matching |

## 7. Where Business Filtering Should Live

Recommended future design:

```text
Raw source CSV
  -> import/staging preservation
  -> data quality report
  -> eligibility/business filtering
  -> core analytical layer
  -> features / scoring / mart
```

This means:

- staging keeps source evidence
- core/features contain analytically relevant records
- excluded records are counted and auditable

Business filtering should not be hidden inside Streamlit UI code.

## 8. Current Gaps To Implement

Highest-priority gaps:

1. Identity/contact preprocessing for true raw exports with email/phone/name.
2. Apetee status mapping and cancellation/no-show policy.
3. Apetee foreign visitor exclusion logic.
4. POS corporate segment exclusion logic.
5. Large-group exclusion/flagging for reservations and POS orders.
6. Business-key deduplication for overlapping monthly exports.
7. Clear import report showing accepted/excluded/warning row counts.
