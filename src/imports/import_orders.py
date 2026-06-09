import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.database.connection import connect
from src.database.schema import initialize_schema
from src.imports.batch import create_id, file_hash_exists
from src.imports.validation import calculate_file_hash, preview_file
from src.transformations.staging.orders import transform_orders_to_staging


def read_orders_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False,
    )


def insert_import_metadata(
    connection,
    path: Path,
    file_hash: str,
    row_count: int,
    created_by: str | None,
) -> tuple[str, str]:
    now = datetime.now()
    batch_id = create_id("batch")
    file_id = create_id("file")

    connection.execute(
        """
        INSERT INTO import_batches (
            batch_id,
            created_at,
            created_by,
            status,
            source_system,
            period_from,
            period_to,
            raw_row_count,
            accepted_row_count,
            duplicate_row_count,
            rejected_row_count,
            warning_count,
            error_count,
            notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            batch_id,
            now,
            created_by,
            "imported",
            "pos",
            None,
            None,
            row_count,
            row_count,
            0,
            0,
            0,
            0,
            "Committed POS orders into stg_orders.",
        ],
    )

    connection.execute(
        """
        INSERT INTO import_files (
            file_id,
            batch_id,
            original_file_name,
            detected_file_type,
            source_system,
            file_hash,
            row_count,
            parsed_at,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            file_id,
            batch_id,
            str(path),
            "pos_orders",
            "pos",
            file_hash,
            row_count,
            now,
            "imported",
        ],
    )

    return batch_id, file_id


def import_orders(path: str | Path, created_by: str | None = None, force: bool = False) -> dict:
    file_path = Path(path)
    preview = preview_file(file_path)

    if preview.detected_schema is None or preview.detected_schema.source_system != "pos":
        raise ValueError(f"File is not a recognized POS orders export: {file_path}")

    if preview.errors:
        raise ValueError(f"File has blocking validation errors: {preview.errors}")

    file_hash = calculate_file_hash(file_path)
    raw = read_orders_csv(file_path)
    staging = transform_orders_to_staging(raw)

    with connect() as connection:
        initialize_schema(connection)

        if file_hash_exists(connection, file_hash) and not force:
            raise ValueError(
                "This file hash already exists in import history. Use --force to import anyway."
            )

        batch_id, file_id = insert_import_metadata(
            connection=connection,
            path=file_path,
            file_hash=file_hash,
            row_count=len(staging),
            created_by=created_by,
        )

        now = datetime.now()
        staging = staging.copy()
        staging.insert(0, "batch_id", batch_id)
        staging.insert(1, "file_id", file_id)
        staging.insert(2, "source_file_hash", file_hash)
        staging["loaded_at"] = now

        output_columns = [
            "batch_id",
            "file_id",
            "source_file_hash",
            "source_row_number",
            "datum",
            "id_zakaznika",
            "ucet",
            "mesto",
            "source_key",
            "polozka",
            "cenova_kategorie",
            "segment",
            "utrata",
            "obed_vecere",
            "jazyk",
            "number_of_covers",
            "loaded_at",
            "row_hash",
        ]

        staging = staging[output_columns]

        connection.register("staging_orders_df", staging)
        connection.execute(
            """
            INSERT OR IGNORE INTO stg_orders
            SELECT * FROM staging_orders_df
            """
        )
        connection.unregister("staging_orders_df")

        inserted_count = connection.execute(
            "SELECT count(*) FROM stg_orders WHERE batch_id = ?",
            [batch_id],
        ).fetchone()[0]

    return {
        "batch_id": batch_id,
        "file_id": file_id,
        "rows_in_file": len(staging),
        "rows_inserted": inserted_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import a POS orders CSV file into DuckDB stg_orders."
    )
    parser.add_argument("path", help="Path to POS orders CSV")
    parser.add_argument("--created-by", default=None, help="Optional user name")
    parser.add_argument("--force", action="store_true", help="Allow repeated file hash import")
    args = parser.parse_args()

    result = import_orders(
        path=args.path,
        created_by=args.created_by,
        force=args.force,
    )

    print("=" * 80)
    print("POS ORDERS IMPORTED")
    print("=" * 80)
    print(f"Batch ID: {result['batch_id']}")
    print(f"File ID: {result['file_id']}")
    print(f"Rows in file: {result['rows_in_file']}")
    print(f"Rows inserted: {result['rows_inserted']}")


if __name__ == "__main__":
    main()

