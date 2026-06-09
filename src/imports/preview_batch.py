import argparse

from src.imports.batch import record_preview_batch


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preview one or more CSV files and record import metadata in DuckDB."
    )
    parser.add_argument("paths", nargs="+", help="CSV files to preview")
    parser.add_argument("--created-by", default=None, help="Optional user name")
    args = parser.parse_args()

    batch = record_preview_batch(args.paths, created_by=args.created_by)

    print("=" * 80)
    print("IMPORT BATCH PREVIEW RECORDED")
    print("=" * 80)
    print(f"Batch ID: {batch.batch_id}")
    print(f"Status: {batch.status}")
    print(f"Raw rows: {batch.raw_row_count}")
    print(f"Accepted rows: {batch.accepted_row_count}")
    print(f"Duplicate rows: {batch.duplicate_row_count}")
    print(f"Rejected rows: {batch.rejected_row_count}")
    print(f"Warnings: {batch.warning_count}")
    print(f"Errors: {batch.error_count}")
    print()
    print("Files:")

    for recorded_file in batch.files:
        preview = recorded_file.preview
        schema = preview.detected_schema
        print("-" * 80)
        print(f"File ID: {recorded_file.file_id}")
        print(f"Path: {preview.path}")
        print(f"Status: {'duplicate' if recorded_file.is_duplicate_file else preview.status}")
        print(f"Rows: {preview.row_count}")
        print(f"Schema: {schema.file_type if schema else 'unknown'}")
        print(f"Source: {schema.source_system if schema else 'unknown'}")

        for error in preview.errors:
            print(f"ERROR: {error}")

        for warning in preview.warnings:
            print(f"WARNING: {warning}")

        if recorded_file.is_duplicate_file:
            print("WARNING: File hash already exists in import history.")


if __name__ == "__main__":
    main()

