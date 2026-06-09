# Batch Import Workflow

This document describes the intended user-triggered import workflow for the local standalone app.

## Goal

The app should let a non-technical or semi-technical user add a new batch of source-system data, for example monthly exports from Apetee, POS, or Mailkit.

The import should be controlled and auditable:

- New data is previewed before being committed.
- Schema issues are reported.
- Duplicate rows are detected.
- Foreign/non-eligible customers can be excluded according to business rules.
- Customer IDs are matched to the internal customer table.
- The local analytical database is extended safely.

## User Flow

```text
1. User opens Streamlit app.
2. User goes to Data Import page.
3. User uploads CSV files or a ZIP archive.
4. App detects or asks for file type/source system.
5. App parses files into temporary import area.
6. App runs validation and duplicate checks.
7. App shows import report.
8. User confirms import or cancels.
9. App commits accepted rows to local database.
10. App updates staging/core/features/mart tables.
11. App shows final import summary.
```

## Current Streamlit Import UI

The Streamlit app now contains a separate `Import dat` section in the sidebar. It is intentionally separated from the customer analytics tabs so the operational data-load workflow does not clutter the marketing analysis views.

Current UI flow:

```text
1. User opens Streamlit dashboard.
2. User opens the `Import dat` section from the sidebar.
3. App shows current database status:
   - latest reservation date
   - latest order date
   - latest email date
   - score date
   - current mart row count
4. User uploads one or more CSV files.
5. User clicks `Zkontrolovat soubory`.
6. App saves uploaded files into `data/imports/ui_uploads/<timestamp>/`.
7. App runs file preview:
   - detects source system and schema
   - counts rows and columns
   - reports errors/warnings
   - checks duplicate file hash
8. User confirms import.
9. App runs `src.pipelines.run_local_refresh`.
10. Pipeline imports files into staging and refreshes:
    - core
    - features
    - ML scoring
    - marketing mart
    - validation report
11. App clears cached dashboard data.
12. User can refresh/use the dashboard with the new mart.
```

Current UI implementation:

```text
app/app.py
```

Current saved upload location:

```text
data/imports/ui_uploads/
```

Pipeline reports are written to:

```text
data/artifacts/pipeline_runs/
```

## Current Deduplication Behavior

The current implementation has two deduplication levels.

File-level deduplication:

- Every uploaded file gets a SHA256 hash.
- If the same file hash already exists in `import_files`, the UI marks it as duplicate.
- By default the import button is disabled for duplicate files.
- The user can explicitly allow repeated import for testing.

Row-level staging protection:

- Staging tables have primary keys based on `row_hash`.
- Imports use `INSERT OR IGNORE`, so rows with the same `row_hash` are not inserted twice.

Important limitation:

- Some current `row_hash` definitions still depend partly on source row position.
- This protects repeated identical exports reasonably well.
- It is not yet a perfect business-key deduplication strategy for overlapping monthly exports where the same reservation/order appears in a different file with a different row position.

Future improvement:

- Define business deduplication keys per source system.
- Examples:
  - POS: customer/order/account/source key/date/item/amount
  - Apetee: reservation source ID if available, otherwise customer/date/time/restaurant/party/status
  - Mailkit: Mailkit send/message/event IDs
- Add import preview metrics for accepted/duplicate/skipped rows before commit.

## Current Period Overlap Validation

The import preview now compares the date range in a selected raw file with the date range already present in the matching staging table.

Current behavior:

- overlap is reported as a warning, not a hard error
- the user can still import after confirmation
- committed imports store `period_from`, `period_to`, and overlap warnings in import metadata

This is intentional because source exports can contain a small intentional overlap. The warning exists to prevent accidental double-loading of monthly batches.

## Current CLI Preview

The first implemented import utility is a safe file preview command. It does not write imported data into analytical tables yet.

Example:

```powershell
.\.venv\Scripts\python.exe -m src.imports.preview_file data\raw\objednavky.csv
```

The command reports:

- File hash.
- Row count.
- Column count.
- Detected source schema.
- Source system.
- Missing required columns.
- Extra columns.
- Errors and warnings.

This CLI command is the foundation for the future Streamlit upload preview.

To record the preview in the local DuckDB import metadata tables:

```powershell
.\.venv\Scripts\python.exe -m src.imports.preview_batch data\raw\objednavky.csv
```

This writes to:

- `import_batches`
- `import_files`
- `import_validation_results`

It still does not commit source rows into staging/core analytical tables.

## Current POS Orders Staging Import

The first committed staging import supports POS orders.

```powershell
.\.venv\Scripts\python.exe -m src.imports.import_orders data\raw\objednavky.csv --created-by analyst
```

This writes normalized rows into:

- `stg_orders`

It also writes import metadata into:

- `import_batches`
- `import_files`

If the same file hash was already imported, the command blocks by default. Use `--force` only for development/testing.

DuckDB is an embedded local database. Write/import commands should run sequentially, not in parallel, because the local database file is locked during writes.

## Import Statuses

Suggested statuses:

| Status | Meaning |
| --- | --- |
| uploaded | Files uploaded but not validated yet |
| validated | Validation completed |
| blocked | Critical validation errors prevent import |
| ready_to_import | User can confirm import |
| imported | Accepted rows committed |
| partially_imported | Some rows imported, some rejected |
| cancelled | User cancelled before commit |
| failed | Unexpected technical failure |

## Import Batch Metadata

Table: `import_batches`

One row means:

- One user-triggered import action.

Suggested columns:

| Column | Type | Description |
| --- | --- | --- |
| batch_id | string | Unique batch ID |
| created_at | timestamp | Batch creation time |
| created_by | string | User name if available |
| status | string | Import status |
| source_system | string | `apetee`, `pos`, `mailkit`, or `mixed` |
| period_from | date | User-declared or inferred period start |
| period_to | date | User-declared or inferred period end |
| raw_row_count | integer | Total raw rows |
| accepted_row_count | integer | Rows accepted into pipeline |
| duplicate_row_count | integer | Rows detected as duplicates |
| rejected_row_count | integer | Rows rejected |
| warning_count | integer | Number of warnings |
| error_count | integer | Number of errors |
| notes | string | Optional user/admin notes |

## Import File Metadata

Table: `import_files`

One row means:

- One uploaded file inside a batch.

Suggested columns:

| Column | Type | Description |
| --- | --- | --- |
| file_id | string | Unique file ID |
| batch_id | string | Parent batch |
| original_file_name | string | Uploaded file name |
| detected_file_type | string | Detected file type |
| source_system | string | Source system |
| file_hash | string | Hash used to detect repeated uploads |
| row_count | integer | Number of parsed rows |
| parsed_at | timestamp | Parse time |
| status | string | File-level status |

## Validation Types

### Schema Validation

Checks:

- Required columns exist.
- Columns can be mapped to known source schema.
- File type is recognized.

Examples:

- Reservation export must contain a date field and customer ID field.
- Order export must contain item name, amount, account/order ID, date, and customer ID.
- Mailkit response export must contain send/message/event identifiers.

### Type Validation

Checks:

- Dates can be parsed.
- Numeric values can be converted.
- Customer IDs are valid or explicitly missing.
- Amounts are valid numbers.

### Business Validation

Checks:

- Reservation dates are in the expected period.
- Order amounts are not extreme or impossible.
- Required customer matching keys exist.
- Email events have campaign/send identifiers.

### Duplicate Validation

Checks:

- Same file was already uploaded.
- Same source row already exists.
- Same source business entity already exists.

Suggested duplicate keys:

Reservations:

```text
source_system + source_reservation_id
```

Fallback if no source reservation ID exists:

```text
customer_source_id + restaurant + reservation_datetime + party_size
```

Orders:

```text
source_system + account_number + item_name + order_date + amount
```

Mailkit events:

```text
ID_send + ID_email + event_type + event_datetime
```

### Eligibility Validation

Checks whether a customer should be included in marketing analytics or campaign exports.

Potential exclusion reasons:

- `non_czech_resident`
- `foreign_visitor`
- `missing_customer_id`
- `unsubscribed`
- `hard_bounce`
- `invalid_email`
- `do_not_contact`

## Customer Matching Workflow

Customer matching should be its own step.

Input:

- Source-system customer IDs from Apetee/POS/Mailkit.
- Existing `customers` table.
- Existing `customer_source_ids` mapping table.

Output:

- Matched internal `customer_id`.
- New customer records if no match exists.
- Review records for ambiguous matches.

Suggested rules:

1. If `(source_system, source_customer_id)` exists in `customer_source_ids`, use the linked `customer_id`.
2. If not found and the source ID is valid, create a new customer or add to match review depending on confidence.
3. If source ID is missing, reject row or keep it in staging as unmatched depending on table type.
4. If multiple possible matches exist, write to `customer_match_review`.

## Commit Behavior

Import should be two-phase:

1. Preview phase:
   - Parse files.
   - Validate.
   - Show report.
   - Do not update core analytical tables yet.

2. Commit phase:
   - Store accepted raw rows.
   - Transform to staging.
   - Apply matching and deduplication.
   - Insert/update core tables.
   - Recalculate features and marts.

This protects users from accidentally corrupting the local database with a bad upload.

## User-Facing Import Report

The Streamlit import page should show:

- Files uploaded.
- Detected source type.
- Period covered.
- Rows parsed.
- Rows accepted.
- Rows rejected.
- Duplicate rows.
- New customers found.
- Customers excluded from marketing.
- Critical errors.
- Warnings.

The user should only see an Import button when there are no blocking errors.
