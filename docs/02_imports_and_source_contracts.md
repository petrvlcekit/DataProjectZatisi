# Imports And Source Contracts

This document defines what the monthly CSV files should look like and how the local import works.

## Monthly Business Process

At the beginning of a month, an analyst imports exports for the previous month:

- Apetee reservation export
- SEPTIM/POS order export
- Mailkit exports if available

The app validates the files, warns about potential issues, imports accepted rows into staging, and rebuilds the analytical layers.

## Import Pipeline

Main entry points:

| Purpose | Code |
| --- | --- |
| File type detection | `src/imports/file_detection.py` |
| Preview and validation | `src/imports/preview_file.py`, `src/imports/preview_batch.py`, `src/imports/validation.py` |
| Period overlap checks | `src/imports/period_validation.py` |
| Staging import | `src/imports/import_staging.py` |
| Batch orchestration | `src/imports/batch.py` |
| Full refresh | `src/pipelines/run_local_refresh.py` |

Current import behavior:

```text
CSV file
  -> detect source schema
  -> validate required columns and types
  -> show errors/warnings
  -> import accepted rows into stg_* table
  -> rebuild core/features/scores/mart
```

Important limitation:

```text
The import is append-to-staging plus full analytical rebuild.
It is not yet a full transactional ingestion system with rollback and rejected-row quarantine.
```

## Shared Rules

### Customer Identity

Current development assumption:

```text
Source files contain a valid internal/anonymized customer ID.
```

The app currently expects a usable customer key such as:

```text
ID_customer
ID
id_customer
```

In future production, source exports may contain emails or other PII. That should be handled through a separate identity/contact mapping layer, not inside analytical features.

### Period Continuity

Monthly batches should normally follow each other without overlap.

Current behavior:

- duplicate file hash is blocked unless forced
- period overlap is a warning
- overlap is not yet a hard block

Recommended future rule:

```text
new batch min date > previous imported max date
```

Allow overlaps only after explicit user confirmation or through a controlled re-import/rollback workflow.

## Apetee Reservation CSV

### Preferred Columns

| Column | Required | Meaning |
| --- | --- | --- |
| `ID` or `ID_customer` | yes | Customer ID |
| `Restaurant` | yes | Restaurant name |
| `Date` | yes | Reservation date |
| `Time` | warning | Reservation time |
| `Guests` | yes | Number of guests |
| `Status` | warning | Reservation status |
| `Table` | optional | Table/room assignment |
| `Segment` | warning | Customer segment/club category |

### Current Transform

Implemented in:

```text
src/transformations/staging/reservations.py
```

The transform:

- normalizes supported historical column variants
- parses date/time
- maps customer ID to internal staging field
- preserves segment and status
- creates import metadata and source row hash

### Current Business Rules

Club/segment logic:

- `Ano` / `Yes` from old exports should be normalized to `club_old`
- `Self-checked Member` should remain identifiable as `self checked member`
- `PRIVATE` and `LOCAL` are non-club local/prospect categories

Reservation status:

- final valid/invalid status mapping is not fully confirmed yet
- waiting list / cancelled / no-show behavior needs business confirmation
- rows with unknown or empty status should be treated carefully in ML

Guests:

- `Guests = 0` should be flagged
- very large groups should be discussed with marketing
- group/corporate/event visits may need exclusion or separate flags

## SEPTIM/POS CSV

### Preferred Columns

| Column | Required | Meaning |
| --- | --- | --- |
| `ID_customer` | yes | Customer ID |
| `RecordNumber` | yes | POS account/visit identifier |
| `Date` | yes | Visit/order date |
| `RecipeDescription` | yes | Item/product name |
| `AmountWithVAT` | yes | Item amount with VAT |
| `SourceKey` or `CenterKey` | warning | Restaurant/source key |
| `Name` or `Segment` | warning | Customer segment/category |
| `DinnerLunchKey` | optional | Lunch/dinner indicator |
| `NumberOfCovers` | optional | Covers, meaning not fully confirmed |
| `CustomerKey` | optional | POS source customer key, not stable enough as main identity |
| `City` | optional | Customer city |
| `PriceCategoryKey` | optional | Price/category code |
| `Language` | optional | Customer language |

### Current Development Source Decision

Current historical development data should use:

```text
data/raw/objednavky_2.csv
```

Reason:

- `objednavky.csv` is redundant
- `objednavky_2.csv` covers the broader historical period
- `objednavky_2.csv` was already cleaned from zero-price package component rows

### Current Transform

Implemented in:

```text
src/transformations/staging/orders.py
```

The transform:

- supports `SourceKey` and `CenterKey`
- supports `Name` and `Segment`
- parses dates and amounts
- preserves item rows
- builds staging hashes and import metadata

Important business rule:

```text
Multiple identical item rows can be legitimate.
They can mean the customer ordered the same item multiple times.
Do not deduplicate POS item rows just because visible columns are equal.
```

### Current Mapping Assumptions

Restaurant:

| Source key | Restaurant |
| --- | --- |
| `121`, `1211` | V Zátiší |
| `123`, `1231` | Mlýnec |

Lunch/dinner:

| DinnerLunchKey | Meaning |
| --- | --- |
| `0` | lunch |
| `1` | dinner |

Open point:

```text
NumberOfCovers must be confirmed before using it as guest count or spend-per-person denominator.
```

## Mailkit CSVs

Mailkit is useful for:

- whether a customer receives emails
- whether a customer reads/clicks emails
- last email date
- contact frequency
- bounce/spam/unsubscribe suppression signals
- campaign attribution analysis

Mailkit is not used as a customer source.

### Current Transform

Implemented in:

```text
src/transformations/staging/mailkit.py
```

Current supported file types:

- sends
- responses
- bounces
- campaign details

The staging transform is intentionally tolerant of optional Mailkit columns because Mailkit files are inconsistent.

### Engagement Rules

Human engagement:

- normal read/open events
- normal click events

Not human engagement:

- botread
- botclick

Suppression signals:

- unsubscribe
- spam complaint
- hard/soft bounce, depending on final business interpretation

The marketing mart already exposes suppression-style fields:

```text
email_marketing_allowed
email_suppression_reason
```

## Import Quality Gaps

Current gaps to improve:

- business-key deduplication for overlapping Apetee/POS extracts
- rejected-row capture into `import_rejected_rows`
- rollback/delete imported batch
- hard-block rules for dangerous overlaps
- clearer user-facing import report
- configurable column mapping UI if source column names change
