from dataclasses import dataclass
from pathlib import Path
import hashlib

import pandas as pd

from src.imports.file_detection import FileSchema, detect_file_schema, normalize_columns


@dataclass(frozen=True)
class FilePreview:
    path: Path
    file_hash: str
    row_count: int
    column_count: int
    columns: list[str]
    detected_schema: FileSchema | None
    missing_required_columns: list[str]
    extra_columns: list[str]
    status: str
    errors: list[str]
    warnings: list[str]


def calculate_file_hash(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def read_csv_header(path: Path) -> list[str]:
    df = pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        nrows=0,
    )

    return [str(column).strip() for column in df.columns]


def count_csv_rows(path: Path) -> int:
    columns = read_csv_header(path)

    if not columns:
        return 0

    return len(pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        usecols=[columns[0]],
    ))


def read_validation_columns(path: Path, columns: list[str]) -> pd.DataFrame:
    header = read_csv_header(path)
    available_columns = [column for column in columns if column in header]

    if not available_columns:
        return pd.DataFrame()

    return pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        dtype="string",
        usecols=available_columns,
        low_memory=False,
    )


def empty_count(series: pd.Series) -> int:
    return int(series.fillna("").astype("string").str.strip().eq("").sum())


def add_date_range_warnings(
    warnings: list[str],
    df: pd.DataFrame,
    column: str,
    label: str,
    dayfirst: bool = True,
) -> None:
    if column not in df.columns:
        return

    parsed = pd.to_datetime(df[column], errors="coerce", dayfirst=dayfirst)
    invalid_count = int(parsed.isna().sum())
    valid = parsed.dropna()

    if invalid_count:
        warnings.append(f"{label}: {invalid_count} rows have an invalid or empty date.")

    if not valid.empty:
        warnings.append(
            f"{label}: detected date range {valid.min().date()} to {valid.max().date()}."
        )


def add_pos_business_warnings(path: Path, schema: FileSchema, warnings: list[str]) -> None:
    df = read_validation_columns(path, [
        "Date",
        "ID_customer",
        "SourceKey",
        "CenterKey",
        "Name",
        "Segment",
        "AmountWithVAT",
        "NumberOfCovers",
    ])

    if df.empty:
        return

    add_date_range_warnings(warnings, df, "Date", "POS")

    if "ID_customer" in df.columns:
        missing = empty_count(df["ID_customer"])
        if missing:
            warnings.append(f"POS: {missing} rows are missing ID_customer.")

    source_column = "SourceKey" if "SourceKey" in df.columns else "CenterKey" if "CenterKey" in df.columns else None
    if source_column:
        known_source_keys = {"121", "1211", "123", "1231"}
        source_values = df[source_column].dropna().astype("string").str.strip()
        unknown = sorted(set(source_values) - known_source_keys)
        if unknown:
            warnings.append(
                "POS: unknown restaurant source keys detected: "
                + ", ".join(unknown[:10])
                + ("..." if len(unknown) > 10 else "")
            )

    segment_column = "Name" if "Name" in df.columns else "Segment" if "Segment" in df.columns else None
    if segment_column:
        missing = empty_count(df[segment_column])
        if missing:
            warnings.append(f"POS: {missing} rows are missing customer segment/category.")

    if "AmountWithVAT" in df.columns:
        amount = pd.to_numeric(
            df["AmountWithVAT"].astype("string").str.replace(",", ".", regex=False),
            errors="coerce",
        )
        invalid = int(amount.isna().sum())
        zero = int(amount.eq(0).sum())
        negative = int(amount.lt(0).sum())
        if invalid:
            warnings.append(f"POS: {invalid} rows have invalid AmountWithVAT.")
        if zero:
            warnings.append(f"POS: {zero} rows have AmountWithVAT = 0. Keep them, but review menu/package handling.")
        if negative:
            warnings.append(f"POS: {negative} rows have negative AmountWithVAT.")

    if "NumberOfCovers" in df.columns:
        covers = pd.to_numeric(df["NumberOfCovers"], errors="coerce")
        non_positive = int(covers.le(0).sum())
        if non_positive:
            warnings.append(f"POS: {non_positive} rows have NumberOfCovers <= 0.")


def add_reservation_business_warnings(path: Path, schema: FileSchema, warnings: list[str]) -> None:
    df = read_validation_columns(path, [
        "Restaurant",
        "Date",
        "Guests",
        "Status",
        "Segment",
        "ID",
        "Datum",
        "Datum a čas",
        "Osoby",
        "Stav",
        "Klub",
        "Restaurace",
        "ID_customer",
        "ID klíč",
    ])

    if df.empty:
        return

    if "Date" in df.columns:
        add_date_range_warnings(warnings, df, "Date", "Apetee reservations")
    elif "Datum" in df.columns:
        add_date_range_warnings(warnings, df, "Datum", "Apetee reservations")
    elif "Datum a čas" in df.columns:
        add_date_range_warnings(warnings, df, "Datum a čas", "Apetee reservations")

    id_column = next((column for column in ["ID", "ID_customer", "ID klíč"] if column in df.columns), None)
    if id_column:
        missing = empty_count(df[id_column])
        if missing:
            warnings.append(f"Apetee reservations: {missing} rows are missing customer ID.")

    guests_column = "Guests" if "Guests" in df.columns else "Osoby" if "Osoby" in df.columns else None
    if guests_column:
        guests = pd.to_numeric(df[guests_column], errors="coerce")
        invalid = int(guests.isna().sum())
        non_positive = int(guests.le(0).sum())
        if invalid:
            warnings.append(f"Apetee reservations: {invalid} rows have invalid guest count.")
        if non_positive:
            warnings.append(f"Apetee reservations: {non_positive} rows have guest count <= 0.")

    restaurant_column = "Restaurant" if "Restaurant" in df.columns else "Restaurace" if "Restaurace" in df.columns else None
    if restaurant_column:
        expected_restaurants = {"V Zátiší", "V Zatisi", "Mlýnec", "Mlynec"}
        restaurants = df[restaurant_column].dropna().astype("string").str.strip()
        unknown = sorted(set(restaurants) - expected_restaurants)
        if unknown:
            warnings.append(
                "Apetee reservations: unknown restaurant names detected: "
                + ", ".join(unknown[:10])
                + ("..." if len(unknown) > 10 else "")
            )

    status_column = "Status" if "Status" in df.columns else "Stav" if "Stav" in df.columns else None
    if status_column:
        missing = empty_count(df[status_column])
        if missing:
            warnings.append(f"Apetee reservations: {missing} rows are missing reservation status.")

    segment_column = "Segment" if "Segment" in df.columns else "Klub" if "Klub" in df.columns else None
    if segment_column:
        missing = empty_count(df[segment_column])
        if missing:
            warnings.append(f"Apetee reservations: {missing} rows are missing segment/club value.")


def add_mailkit_business_warnings(path: Path, schema: FileSchema, warnings: list[str]) -> None:
    df = read_validation_columns(path, [
        "message_date",
        "date",
        "id_customer",
        "ID_customer",
        "type",
        "ID_send",
        "ID_send_message",
        "ID_SEND_MESSGE",
        "ID_email",
        "ID_EMAIL",
    ])

    if df.empty:
        return

    if schema.file_type == "mailkit_sends":
        add_date_range_warnings(warnings, df, "message_date", "Mailkit sends")
        id_column = "id_customer" if "id_customer" in df.columns else "ID_customer" if "ID_customer" in df.columns else None
        if id_column is None:
            warnings.append("Mailkit sends: customer ID column is missing.")
        else:
            missing = empty_count(df[id_column])
            if missing:
                warnings.append(f"Mailkit sends: {missing} rows are missing customer ID.")

    if schema.file_type == "mailkit_responses":
        add_date_range_warnings(warnings, df, "date", "Mailkit responses")
        if "id_customer" not in df.columns and "ID_customer" not in df.columns:
            warnings.append("Mailkit responses: customer ID column is missing; customer matching must use message-level keys.")
        if "type" in df.columns:
            event_type = df["type"].fillna("").astype("string").str.strip().str.lower()
            known_types = {
                "read",
                "click",
                "preview",
                "botread",
                "botclick",
                "unsubscribe",
                "timeout-unsubscribe",
                "spam_report",
            }
            unknown = sorted(set(event_type[event_type != ""]) - known_types)
            suppressions = int(event_type.isin({"unsubscribe", "timeout-unsubscribe", "spam_report"}).sum())
            if unknown:
                samples = [value[:60] + ("..." if len(value) > 60 else "") for value in unknown[:5]]
                warnings.append(
                    f"Mailkit responses: {len(unknown)} unknown event type values detected. "
                    + "Samples: "
                    + ", ".join(samples)
                )
            if suppressions:
                warnings.append(f"Mailkit responses: {suppressions} unsubscribe/spam-report events detected.")

    if schema.file_type == "mailkit_bounces":
        if "id_customer" not in df.columns and "ID_customer" not in df.columns:
            warnings.append("Mailkit bounces: customer ID column is missing; customer matching must use message-level keys.")


def add_business_warnings(path: Path, schema: FileSchema, warnings: list[str]) -> None:
    if schema.source_system == "pos":
        add_pos_business_warnings(path, schema, warnings)
    elif schema.source_system == "apetee":
        add_reservation_business_warnings(path, schema, warnings)
    elif schema.source_system == "mailkit":
        add_mailkit_business_warnings(path, schema, warnings)


def preview_file(path: str | Path) -> FilePreview:
    file_path = Path(path)
    errors: list[str] = []
    warnings: list[str] = []

    if not file_path.exists():
        return FilePreview(
            path=file_path,
            file_hash="",
            row_count=0,
            column_count=0,
            columns=[],
            detected_schema=None,
            missing_required_columns=[],
            extra_columns=[],
            status="blocked",
            errors=[f"File does not exist: {file_path}"],
            warnings=[],
        )

    if file_path.suffix.lower() != ".csv":
        warnings.append("File does not have .csv extension.")

    file_hash = calculate_file_hash(file_path)

    try:
        columns = read_csv_header(file_path)
        row_count = count_csv_rows(file_path)
    except Exception as exc:
        return FilePreview(
            path=file_path,
            file_hash=file_hash,
            row_count=0,
            column_count=0,
            columns=[],
            detected_schema=None,
            missing_required_columns=[],
            extra_columns=[],
            status="blocked",
            errors=[f"Could not parse CSV file: {exc}"],
            warnings=warnings,
        )

    detected_schema = detect_file_schema(columns)
    column_set = normalize_columns(columns)

    if detected_schema is None:
        errors.append("Could not detect known source file schema.")
        missing_required_columns: list[str] = []
        extra_columns = columns
    else:
        missing_required_columns = sorted(
            detected_schema.required_columns - column_set
        )
        known_columns = detected_schema.required_columns | detected_schema.optional_columns
        extra_columns = sorted(column_set - known_columns)

        if missing_required_columns:
            errors.append(
                f"Missing required columns: {', '.join(missing_required_columns)}"
            )

        if extra_columns:
            warnings.append(
                f"File contains extra columns not used by current contract: {', '.join(extra_columns)}"
            )

        if not missing_required_columns:
            try:
                add_business_warnings(file_path, detected_schema, warnings)
            except Exception as exc:
                warnings.append(f"Could not run business validation checks: {exc}")

    if row_count == 0:
        warnings.append("File contains zero data rows.")

    status = "ready_to_import" if not errors else "blocked"

    return FilePreview(
        path=file_path,
        file_hash=file_hash,
        row_count=row_count,
        column_count=len(columns),
        columns=columns,
        detected_schema=detected_schema,
        missing_required_columns=missing_required_columns,
        extra_columns=extra_columns,
        status=status,
        errors=errors,
        warnings=warnings,
    )
