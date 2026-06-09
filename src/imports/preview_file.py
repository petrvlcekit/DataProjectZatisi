import argparse

from src.imports.validation import preview_file


def print_preview(path: str) -> None:
    preview = preview_file(path)

    print("=" * 80)
    print("IMPORT FILE PREVIEW")
    print("=" * 80)
    print(f"File: {preview.path}")
    print(f"Status: {preview.status}")
    print(f"SHA256: {preview.file_hash}")
    print(f"Rows: {preview.row_count}")
    print(f"Columns: {preview.column_count}")

    if preview.detected_schema is None:
        print("Detected schema: unknown")
    else:
        print(f"Detected schema: {preview.detected_schema.file_type}")
        print(f"Source system: {preview.detected_schema.source_system}")
        print(f"Description: {preview.detected_schema.description}")

    if preview.errors:
        print()
        print("Errors:")
        for error in preview.errors:
            print(f"- {error}")

    if preview.warnings:
        print()
        print("Warnings:")
        for warning in preview.warnings:
            print(f"- {warning}")

    print()
    print("Columns:")
    for column in preview.columns:
        print(f"- {column}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preview and validate a source-system CSV file before import."
    )
    parser.add_argument("path", help="Path to CSV file")
    args = parser.parse_args()

    print_preview(args.path)


if __name__ == "__main__":
    main()

