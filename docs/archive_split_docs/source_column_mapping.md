# Source Column Mapping Methodology

This document defines how source-system export columns should be mapped into the app's internal staging schemas.

The current raw exports are not fully consistent. The import layer should therefore use explicit file-type detection and source-to-target column mapping.

For business meaning, data quality rules, and open questions about raw exports, see `raw_source_contracts.md`.

If a source export changes column names in the future, the app should allow an analyst/admin to map source columns to the expected staging fields before confirming import.

## General Rules

1. Analytical tables should use internal/anonymized `id_zakaznika` / `customer_id`.
2. Real emails and contact details should remain in identity/contact tables, not in behavioral feature tables.
3. Extra source columns can be ignored unless they are needed for analytics, customer matching, or audit.
4. Required source columns must either be present or manually mapped during import.
5. The import preview should show:
   - detected file type,
   - missing required fields,
   - extra ignored fields,
   - row count,
   - duplicate file warning.
6. Source data should first land in staging. Core/features/marts should be built from staging, not directly from raw files.

## Club, Private, And Local Segments

Club membership must be separated from broader customer segment labels.

Important interpretation:

- `PRIVATE` means the customer is not a club member.
- `LOCAL` means the customer is not a club member.
- Private/local customers are still analytically and commercially important because they can be Czech/local prospects and potential regular guests.
- Club membership should only be true for explicit club-like segments such as membership, elite, lover, gold, green, or direct yes/member flags.

The core layer should therefore store both:

```text
is_club_member
customer_segment_type
is_local_prospect
```

This avoids treating all known/local customers as club members.

## Future UI Column Mapping

If automatic detection fails or required fields are missing, the Data Import page should offer a mapping UI:

```text
Expected field: id_zakaznika
Source column:  [dropdown of uploaded CSV columns]

Expected field: datum
Source column:  [dropdown]

Expected field: utrata
Source column:  [dropdown]
```

The mapping can be stored as an import profile:

```text
import_mapping_profiles
- profile_id
- source_system
- file_type
- expected_field
- source_column
- created_at
- created_by
```

This would let the app handle small source export naming changes without code changes.

## POS Orders Result Schema

Target table:

- `stg_orders`

One row:

- One POS order item/order line.

Result columns:

| Target column | Current source mapping |
| --- | --- |
| datum | `Date` |
| id_zakaznika | `ID_customer` |
| ucet | `RecordNumber` |
| mesto | `City` |
| source_key | `SourceKey` or `CenterKey` |
| polozka | `RecipeDescription` |
| cenova_kategorie | `PriceCategoryKey` |
| segment | `Name` or `Segment` |
| utrata | `AmountWithVAT` |
| obed_vecere | `DinnerLunchKey` |
| jazyk | `Language` |
| number_of_covers | `NumberOfCovers` |

Known variants:

- `objednavky.csv`: redundant historical file for the current build; do not use together with `objednavky_2.csv`.
- `objednavky_2.csv`: current development POS source; uses `CenterKey` and `Segment`, covers the wider historical period, and is cleaned from zero-price menu/component rows.

Segment column rule:

- Use `Segment` when present.
- Otherwise use `Name`.
- Segment selection is independent of whether the file contains `SourceKey` or `CenterKey`.

## Apetee Reservations Result Schema

Target table:

- `stg_reservations`

One row:

- One reservation.

Result columns:

| Target column | Current source mapping |
| --- | --- |
| datum | `Date`, `Datum`, or date part of `Datum a čas` |
| cas | `Time`, time part of `Datum`, or time part of `Datum a čas` |
| restaurace | `Restaurant`, `Restaurace`, or fixed value if missing |
| id_zakaznika | `ID`, `ID_customer`, or `ID klíč` |
| osoby | `Guests` or `Osoby` |
| stoly | `Table` or `Stoly` |
| segment | `Segment` or `Klub` |
| status | `Status` or `Stav` |
| jazyk | `Jazyk` when present |

Known variants:

- `rezervace.csv`: full English-like schema with separate `Date` and `Time`.
- `rezervace_2.csv`: Czech schema with `Datum`, `Restaurace`, `Klub`.
- `rezervace_3.csv`: combined datetime, no restaurant; current default is `V Zátiší`.
- `rezervace_4.csv`: minimal combined datetime; current default is `V Zátiší`.
- `rezervace_5.csv`: minimal combined datetime with language; current default is `Mlýnec`.

Important:

- Fixed restaurant defaults are source-specific assumptions and should be documented in import preview.

## Mailkit Sends Result Schema

Target table:

- `stg_mailkit_sends`

One row:

- One email send record.

Result columns:

| Target column | Current source mapping |
| --- | --- |
| message_date | `message_date` |
| date_sent | `date_sent` |
| email_date | `email_date` |
| id_zakaznika | `id_customer` or `ID_customer` |
| id_send | `ID_send` |
| id_email | `ID_email` |
| id_message | `ID_message` |
| id_send_message | `ID_send_message` |
| campaign_name | `campaign_name` |
| subject | `subject` |
| message_status | `message_status` |
| s_country | `s_country` |
| s_city | `s_city` |
| country | `country` |
| city | `city` |

Known variants:

- `mailkit.csv`: uses `id_customer`.
- `mailkit_2.csv`: uses `ID_customer`.

## Mailkit Responses Result Schema

Target table:

- `stg_mailkit_responses`

One row:

- One Mailkit response event.

Result columns:

| Target column | Current source mapping |
| --- | --- |
| event_date | `date` |
| id_zakaznika | `id_customer` when present |
| event_type | `type` |
| link_type | `link_type` |
| campaign_name | `campaign_name` |
| subject | `subject` |
| id_send | `ID_send` |
| id_email | `ID_email` |
| id_message | `ID_message` |
| id_send_message | `ID_send_message` |
| id_url | `ID_url` |
| id_log | `ID_log` |
| link_text | `link_text` |
| link_url | `link_url` |
| country | `country` |
| city | `city` |

Known variants:

- `mailkit_responses.csv`: does not include customer ID.
- `mailkit_responses_2.csv`: includes `id_customer`.

Important:

- Rows without `id_zakaznika` should stay in staging.
- Customer ID can be resolved later through `stg_mailkit_sends` using `id_send`.
- Rows that still cannot be matched can be excluded from customer-level features but should remain auditable.

## Mailkit Bounces Result Schema

Target table:

- `stg_mailkit_bounces`

One row:

- One Mailkit bounce record.

Result columns:

| Target column | Current source mapping |
| --- | --- |
| id_zakaznika | `id_customer` when present |
| id_send | `ID_SEND` |
| id_send_message | `ID_SEND_MESSGE` |
| id_email | `ID_EMAIL` |
| id_message | `ID_MESSAGE` |
| id_undelivered_log | `ID_UNDELIVERED_LOG` |
| recipient_status | `RECIPIENT_STATUS` |
| bounce_cat | `BOUNCE_CAT` |
| status | `STATUS` |
| campaign_name | `CAMPAIGN_NAME` |
| subject | `SUBJECT` |
| text_status | `TEXT_STATUS` |
| remote_mta | `REMOTE_MTA` |

Known variants:

- `mailkit_bounce_responses.csv`: no customer ID.
- `mailkit_bounce_responses_2.csv`: includes `id_customer`.

Important:

- The source column `ID_SEND_MESSGE` appears misspelled. It should map to internal `id_send_message`.

## Campaign Details Result Schema

Target table:

- `stg_campaign_details`

One row:

- One campaign/send summary row.

Result columns:

| Target column | Current source mapping |
| --- | --- |
| campaign_date | `DATE` |
| campaign_date_only | `DATE2` |
| id_send | `ID_SEND` |
| campaign_name | `Zdroj.Název` |
| subject | `SUBJECT` |
| sender | `FROM` |
| send_count | `SEND_COUNT` |
| delivered_count | `DELIVERED_COUNT` |
| read_count | `READ_COUNT` |
| read_count_u | `READ_COUNT_U` |
| click_count | `CLICK_COUNT` |
| click_count_u | `CLICK_COUNT_U` |
| click_rate | `CLICK_RATE` |
| click_rate2 | `CLICK_RATE2` |
| unsubscribe_count | `UNSUBSCRIBE` |
| spam_report_count | `SPAM_REPORT` |

Known variants:

- `campaign_details.csv` and `campaign_details_2.csv` have the same column set in different order.

## Current Import Test Results

All current raw files can be imported into staging:

| Table | Rows imported |
| --- | ---: |
| `stg_reservations` | 18,968 |
| `stg_orders` | 106,903 |
| `stg_mailkit_sends` | 491,558 |
| `stg_mailkit_responses` | 421,425 |
| `stg_mailkit_bounces` | 1,598 |
| `stg_campaign_details` | 3,422 |

Note:

- `stg_mailkit_responses` has more rows than the old processed `mailkit_responses_unified.csv`, because staging keeps rows even when customer ID is not yet matched.
