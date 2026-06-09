import hashlib

import pandas as pd


def map_orders_columns(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw.copy()

    if "SourceKey" in raw.columns:
        source_key_column = "SourceKey"
    elif "CenterKey" in raw.columns:
        source_key_column = "CenterKey"
    else:
        raise ValueError("Orders file must contain SourceKey or CenterKey.")

    if "Segment" in raw.columns:
        segment_column = "Segment"
    elif "Name" in raw.columns:
        segment_column = "Name"
    else:
        raise ValueError("Orders file must contain Segment or Name.")

    result = pd.DataFrame({
        "datum": raw["Date"],
        "id_zakaznika": raw["ID_customer"],
        "ucet": raw["RecordNumber"],
        "mesto": raw["City"],
        "source_key": raw[source_key_column],
        "polozka": raw["RecipeDescription"],
        "cenova_kategorie": raw["PriceCategoryKey"],
        "segment": raw[segment_column],
        "utrata": raw["AmountWithVAT"],
        "obed_vecere": raw["DinnerLunchKey"],
        "jazyk": raw["Language"],
        "number_of_covers": raw["NumberOfCovers"],
    })

    return result


def clean_orders(mapped: pd.DataFrame) -> pd.DataFrame:
    df = mapped.copy()
    df = df.replace("", pd.NA)

    df["datum"] = pd.to_datetime(
        df["datum"],
        format="%d.%m.%Y",
        errors="coerce",
    ).dt.date

    for column in [
        "id_zakaznika",
        "ucet",
        "source_key",
        "cenova_kategorie",
        "obed_vecere",
    ]:
        df[column] = (
            pd.to_numeric(df[column], errors="coerce")
            .astype("Int64")
            .astype("string")
        )

    df["number_of_covers"] = pd.to_numeric(
        df["number_of_covers"],
        errors="coerce",
    ).astype("Int64")

    df["utrata"] = (
        df["utrata"]
        .astype("string")
        .str.replace(",", ".", regex=False)
    )
    df["utrata"] = pd.to_numeric(df["utrata"], errors="coerce")

    for column in ["mesto", "polozka", "segment", "jazyk"]:
        df[column] = df[column].astype("string").str.strip()

    df["segment"] = df["segment"].replace({
        "Ano": "club_old",
        "Yes": "club_old",
        "Self-checked Member": "self checked member",
    })

    return df


def create_row_hash(row: pd.Series) -> str:
    values = [
        row.get("source_row_number"),
        row.get("datum"),
        row.get("id_zakaznika"),
        row.get("ucet"),
        row.get("source_key"),
        row.get("polozka"),
        row.get("utrata"),
    ]
    raw_key = "|".join("" if pd.isna(value) else str(value) for value in values)
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def transform_orders_to_staging(raw: pd.DataFrame) -> pd.DataFrame:
    mapped = map_orders_columns(raw)
    cleaned = clean_orders(mapped)
    cleaned = cleaned.reset_index(drop=True)
    cleaned["source_row_number"] = cleaned.index + 1
    cleaned["row_hash"] = cleaned.apply(create_row_hash, axis=1)

    return cleaned
