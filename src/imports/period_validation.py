from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.imports.file_detection import FileSchema


@dataclass(frozen=True)
class PeriodCheck:
    period_from: object | None
    period_to: object | None
    existing_from: object | None
    existing_to: object | None
    warnings: list[str]


FILE_PERIOD_COLUMNS = {
    "apetee_reservations_v1": "Date",
    "apetee_reservations_v2": "Datum",
    "apetee_reservations_v3": "Datum a čas",
    "apetee_reservations_v4": "Datum a čas",
    "apetee_reservations_v5": "Datum a čas",
    "pos_orders_v1": "Date",
    "pos_orders_v2": "Date",
    "mailkit_sends": "message_date",
    "mailkit_responses": "date",
    "mailkit_campaign_details": "DATE",
}


EXISTING_PERIOD_QUERIES = {
    "apetee": "SELECT min(datum), max(datum) FROM stg_reservations",
    "pos": "SELECT min(datum), max(datum) FROM stg_orders",
    "mailkit_sends": "SELECT CAST(min(message_date) AS DATE), CAST(max(message_date) AS DATE) FROM stg_mailkit_sends",
    "mailkit_responses": "SELECT CAST(min(event_date) AS DATE), CAST(max(event_date) AS DATE) FROM stg_mailkit_responses",
    "mailkit_campaign_details": "SELECT min(campaign_date_only), max(campaign_date_only) FROM stg_campaign_details",
}


def get_file_period(path: str | Path, schema: FileSchema) -> tuple[object | None, object | None]:
    column = FILE_PERIOD_COLUMNS.get(schema.file_type)
    if column is None:
        return None, None

    header = pd.read_csv(path, sep=";", encoding="utf-8-sig", nrows=0).columns
    if column not in header:
        return None, None

    df = pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        dtype="string",
        usecols=[column],
    )
    parsed = pd.to_datetime(df[column], errors="coerce", dayfirst=True).dropna()

    if parsed.empty:
        return None, None

    return parsed.min().date(), parsed.max().date()


def get_existing_period(connection, schema: FileSchema) -> tuple[object | None, object | None]:
    key = schema.file_type if schema.file_type in EXISTING_PERIOD_QUERIES else schema.source_system
    query = EXISTING_PERIOD_QUERIES.get(key)

    if query is None:
        return None, None

    try:
        result = connection.execute(query).fetchone()
    except Exception:
        return None, None

    if result is None:
        return None, None

    return result[0], result[1]


def check_period_overlap(connection, path: str | Path, schema: FileSchema) -> PeriodCheck:
    period_from, period_to = get_file_period(path, schema)
    existing_from, existing_to = get_existing_period(connection, schema)
    warnings: list[str] = []

    if period_from is None or period_to is None:
        return PeriodCheck(period_from, period_to, existing_from, existing_to, warnings)

    if existing_from is None or existing_to is None:
        return PeriodCheck(period_from, period_to, existing_from, existing_to, warnings)

    if period_from <= existing_to and period_to >= existing_from:
        warnings.append(
            "Import period overlaps existing data for this source/table: "
            f"new {period_from} to {period_to}, existing {existing_from} to {existing_to}."
        )
    elif period_from > existing_to:
        gap_days = (period_from - existing_to).days - 1
        if gap_days > 1:
            warnings.append(
                "Import period starts after the current database period with a gap: "
                f"new {period_from} to {period_to}, existing up to {existing_to}, gap {gap_days} days."
            )
    elif period_to < existing_from:
        warnings.append(
            "Import period is older than the current database period: "
            f"new {period_from} to {period_to}, existing starts {existing_from}."
        )

    return PeriodCheck(period_from, period_to, existing_from, existing_to, warnings)
