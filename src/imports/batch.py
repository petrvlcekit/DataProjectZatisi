from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import uuid

from src.database.connection import connect
from src.database.schema import initialize_schema
from src.imports.period_validation import check_period_overlap
from src.imports.validation import FilePreview, preview_file


@dataclass(frozen=True)
class RecordedFilePreview:
    file_id: str
    preview: FilePreview
    is_duplicate_file: bool


@dataclass(frozen=True)
class RecordedBatchPreview:
    batch_id: str
    status: str
    files: list[RecordedFilePreview]
    raw_row_count: int
    accepted_row_count: int
    duplicate_row_count: int
    rejected_row_count: int
    warning_count: int
    error_count: int


def create_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def get_batch_source_system(previews: list[FilePreview]) -> str:
    source_systems = {
        preview.detected_schema.source_system
        for preview in previews
        if preview.detected_schema is not None
    }

    if len(source_systems) == 1:
        return next(iter(source_systems))

    if len(source_systems) > 1:
        return "mixed"

    return "unknown"


def file_hash_exists(connection, file_hash: str) -> bool:
    return connection.execute(
        "SELECT count(*) FROM import_files WHERE file_hash = ?",
        [file_hash],
    ).fetchone()[0] > 0


def record_validation_messages(
    connection,
    batch_id: str,
    file_id: str,
    preview: FilePreview,
    duplicate_file: bool,
) -> None:
    now = datetime.now()
    rows = []

    for message in preview.errors:
        rows.append((
            create_id("validation"),
            batch_id,
            file_id,
            "error",
            "file_preview",
            message,
            now,
        ))

    for message in preview.warnings:
        rows.append((
            create_id("validation"),
            batch_id,
            file_id,
            "warning",
            "file_preview",
            message,
            now,
        ))

    if duplicate_file:
        rows.append((
            create_id("validation"),
            batch_id,
            file_id,
            "warning",
            "deduplication",
            "File hash already exists in import history.",
            now,
        ))

    if not rows:
        return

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


def record_preview_batch(paths: list[str | Path], created_by: str | None = None) -> RecordedBatchPreview:
    previews = [preview_file(path) for path in paths]

    batch_id = create_id("batch")
    now = datetime.now()

    with connect() as connection:
        initialize_schema(connection)

        recorded_files: list[RecordedFilePreview] = []
        duplicate_row_count = 0
        warning_count = 0
        error_count = 0

        for preview in previews:
            duplicate_file = bool(preview.file_hash) and file_hash_exists(
                connection,
                preview.file_hash,
            )

            if preview.detected_schema is not None and not preview.errors:
                period_check = check_period_overlap(
                    connection,
                    preview.path,
                    preview.detected_schema,
                )
                preview.warnings.extend(period_check.warnings)

            if duplicate_file:
                duplicate_row_count += preview.row_count

            warning_count += len(preview.warnings) + (1 if duplicate_file else 0)
            error_count += len(preview.errors)

            file_id = create_id("file")
            recorded_files.append(RecordedFilePreview(
                file_id=file_id,
                preview=preview,
                is_duplicate_file=duplicate_file,
            ))

        raw_row_count = sum(preview.row_count for preview in previews)
        rejected_row_count = sum(
            preview.row_count for preview in previews
            if preview.status == "blocked"
        )
        accepted_row_count = raw_row_count - rejected_row_count - duplicate_row_count

        status = "blocked" if error_count > 0 else "ready_to_import"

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
                status,
                get_batch_source_system(previews),
                None,
                None,
                raw_row_count,
                accepted_row_count,
                duplicate_row_count,
                rejected_row_count,
                warning_count,
                error_count,
                "Preview only. No source rows committed to analytical tables.",
            ],
        )

        for recorded_file in recorded_files:
            preview = recorded_file.preview
            detected_schema = preview.detected_schema
            file_status = "duplicate" if recorded_file.is_duplicate_file else preview.status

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
                    recorded_file.file_id,
                    batch_id,
                    str(preview.path),
                    detected_schema.file_type if detected_schema else None,
                    detected_schema.source_system if detected_schema else None,
                    preview.file_hash,
                    preview.row_count,
                    now,
                    file_status,
                ],
            )

            record_validation_messages(
                connection=connection,
                batch_id=batch_id,
                file_id=recorded_file.file_id,
                preview=preview,
                duplicate_file=recorded_file.is_duplicate_file,
            )

    return RecordedBatchPreview(
        batch_id=batch_id,
        status=status,
        files=recorded_files,
        raw_row_count=raw_row_count,
        accepted_row_count=accepted_row_count,
        duplicate_row_count=duplicate_row_count,
        rejected_row_count=rejected_row_count,
        warning_count=warning_count,
        error_count=error_count,
    )
