import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.database.connection import connect
from src.database.schema import initialize_schema
from src.imports.batch import create_id, file_hash_exists
from src.imports.period_validation import check_period_overlap
from src.imports.validation import calculate_file_hash, preview_file
from src.transformations.staging.campaigns import transform_campaign_details_to_staging
from src.transformations.staging.mailkit import (
    transform_mailkit_bounces_to_staging,
    transform_mailkit_responses_to_staging,
    transform_mailkit_sends_to_staging,
)
from src.transformations.staging.orders import transform_orders_to_staging
from src.transformations.staging.reservations import transform_reservations_to_staging


STAGING_TABLES = {
    "apetee_reservations_v1": "stg_reservations",
    "apetee_reservations_v2": "stg_reservations",
    "apetee_reservations_v3": "stg_reservations",
    "apetee_reservations_v4": "stg_reservations",
    "apetee_reservations_v5": "stg_reservations",
    "pos_orders_v1": "stg_orders",
    "pos_orders_v2": "stg_orders",
    "mailkit_sends": "stg_mailkit_sends",
    "mailkit_responses": "stg_mailkit_responses",
    "mailkit_bounces": "stg_mailkit_bounces",
    "mailkit_campaign_details": "stg_campaign_details",
}


TRANSFORMERS = {
    "apetee_reservations_v1": transform_reservations_to_staging,
    "apetee_reservations_v2": transform_reservations_to_staging,
    "apetee_reservations_v3": transform_reservations_to_staging,
    "apetee_reservations_v4": transform_reservations_to_staging,
    "apetee_reservations_v5": transform_reservations_to_staging,
    "pos_orders_v1": transform_orders_to_staging,
    "pos_orders_v2": transform_orders_to_staging,
    "mailkit_sends": transform_mailkit_sends_to_staging,
    "mailkit_responses": transform_mailkit_responses_to_staging,
    "mailkit_bounces": transform_mailkit_bounces_to_staging,
    "mailkit_campaign_details": transform_campaign_details_to_staging,
}


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        dtype="string",
        low_memory=False,
    )


def insert_metadata(
    connection,
    path: Path,
    file_type: str,
    source_system: str,
    file_hash: str,
    row_count: int,
    created_by: str | None,
    period_from=None,
    period_to=None,
    warning_count: int = 0,
    notes: str | None = None,
) -> tuple[str, str]:
    now = datetime.now()
    batch_id = create_id("batch")
    file_id = create_id("file")

    connection.execute(
        """
        INSERT INTO import_batches (
            batch_id, created_at, created_by, status, source_system,
            period_from, period_to, raw_row_count, accepted_row_count,
            duplicate_row_count, rejected_row_count, warning_count,
            error_count, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            batch_id,
            now,
            created_by,
            "imported",
            source_system,
            period_from,
            period_to,
            row_count,
            row_count,
            0,
            0,
            warning_count,
            0,
            notes or f"Committed {file_type} into staging.",
        ],
    )

    connection.execute(
        """
        INSERT INTO import_files (
            file_id, batch_id, original_file_name, detected_file_type,
            source_system, file_hash, row_count, parsed_at, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            file_id,
            batch_id,
            str(path),
            file_type,
            source_system,
            file_hash,
            row_count,
            now,
            "imported",
        ],
    )

    return batch_id, file_id


def insert_validation_warnings(connection, batch_id: str, file_id: str, warnings: list[str]) -> None:
    if not warnings:
        return

    now = datetime.now()
    rows = [
        (
            create_id("validation"),
            batch_id,
            file_id,
            "warning",
            "period_validation",
            warning,
            now,
        )
        for warning in warnings
    ]

    connection.executemany(
        """
        INSERT INTO import_validation_results (
            validation_id,
            batch_id,
            file_id,
            severity,
            validation_stage,
            message,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def add_import_columns(df: pd.DataFrame, batch_id: str, file_id: str, file_hash: str) -> pd.DataFrame:
    output = df.copy()
    output.insert(0, "batch_id", batch_id)
    output.insert(1, "file_id", file_id)
    output.insert(2, "source_file_hash", file_hash)
    output["loaded_at"] = datetime.now()
    return output


def import_file_to_staging(path: str | Path, created_by: str | None = None, force: bool = False) -> dict:
    # This is the commit step for one accepted source CSV file:
    # validate/detect schema -> transform into canonical staging columns ->
    # record import metadata -> append rows into the matching stg_* table.
    # Analytical layers are rebuilt by run_local_refresh after all imports finish.
    file_path = Path(path)
    preview = preview_file(file_path)

    if preview.detected_schema is None:
        raise ValueError(f"Unknown file schema: {file_path}")

    if preview.errors:
        raise ValueError(f"File has blocking validation errors: {preview.errors}")

    file_type = preview.detected_schema.file_type
    source_system = preview.detected_schema.source_system

    if file_type not in TRANSFORMERS:
        raise ValueError(f"No staging transformer registered for file type: {file_type}")

    file_hash = calculate_file_hash(file_path)
    raw = read_csv(file_path)
    staged = TRANSFORMERS[file_type](raw)
    table = STAGING_TABLES[file_type]

    with connect() as connection:
        initialize_schema(connection)

        if file_hash_exists(connection, file_hash) and not force:
            raise ValueError(
                "This file hash already exists in import history. Use --force to import anyway."
            )

        period_check = check_period_overlap(connection, file_path, preview.detected_schema)
        period_notes = f"Committed {file_type} into staging."
        if period_check.period_from is not None and period_check.period_to is not None:
            period_notes += f" Source period {period_check.period_from} to {period_check.period_to}."

        batch_id, file_id = insert_metadata(
            connection=connection,
            path=file_path,
            file_type=file_type,
            source_system=source_system,
            file_hash=file_hash,
            row_count=len(staged),
            created_by=created_by,
            period_from=period_check.period_from,
            period_to=period_check.period_to,
            warning_count=len(period_check.warnings),
            notes=period_notes,
        )
        insert_validation_warnings(connection, batch_id, file_id, period_check.warnings)

        staged = add_import_columns(staged, batch_id, file_id, file_hash)
        connection.register("staged_df", staged)
        columns = list(staged.columns)
        column_sql = ", ".join(columns)
        connection.execute(
            f"INSERT OR IGNORE INTO {table} ({column_sql}) SELECT {column_sql} FROM staged_df"
        )
        connection.unregister("staged_df")

        inserted_count = connection.execute(
            f"SELECT count(*) FROM {table} WHERE batch_id = ?",
            [batch_id],
        ).fetchone()[0]

    return {
        "path": str(file_path),
        "batch_id": batch_id,
        "file_id": file_id,
        "file_type": file_type,
        "source_system": source_system,
        "table": table,
        "period_from": str(period_check.period_from) if period_check.period_from is not None else None,
        "period_to": str(period_check.period_to) if period_check.period_to is not None else None,
        "warnings": period_check.warnings,
        "rows_in_file": len(staged),
        "rows_inserted": inserted_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Import known raw CSV files into DuckDB staging tables.")
    parser.add_argument("paths", nargs="+", help="CSV files to import")
    parser.add_argument("--created-by", default=None, help="Optional user name")
    parser.add_argument("--force", action="store_true", help="Allow repeated file hash import")
    args = parser.parse_args()

    for path in args.paths:
        result = import_file_to_staging(path, created_by=args.created_by, force=args.force)
        print("=" * 80)
        print("STAGING IMPORTED")
        print("=" * 80)
        print(f"Path: {result['path']}")
        print(f"File type: {result['file_type']}")
        print(f"Source: {result['source_system']}")
        print(f"Table: {result['table']}")
        print(f"Batch ID: {result['batch_id']}")
        print(f"Period: {result['period_from']} to {result['period_to']}")
        print(f"Rows in file: {result['rows_in_file']}")
        print(f"Rows inserted: {result['rows_inserted']}")
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")


if __name__ == "__main__":
    main()
