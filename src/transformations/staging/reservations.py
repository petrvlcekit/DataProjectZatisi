import hashlib

import pandas as pd


def transform_reservations_to_staging(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw.copy()
    columns = set(raw.columns)

    if {"Restaurant", "Date", "Time", "Guests", "Status", "Table", "Segment", "ID"}.issubset(columns):
        datetime_col = pd.to_datetime(
            raw["Date"].astype("string") + " " + raw["Time"].astype("string"),
            format="%d.%m.%Y %H:%M:%S",
            errors="coerce",
        )
        result = pd.DataFrame({
            "datum": datetime_col.dt.date,
            "cas": datetime_col.dt.time.astype("string"),
            "restaurace": raw["Restaurant"],
            "id_zakaznika": raw["ID"],
            "osoby": raw["Guests"],
            "stoly": raw["Table"],
            "segment": raw["Segment"],
            "status": raw["Status"],
            "jazyk": pd.NA,
        })
    elif {"Datum", "Osoby", "Stoly", "Status", "Klub", "Restaurace", "ID_customer"}.issubset(columns):
        datetime_col = pd.to_datetime(raw["Datum"], format="%d.%m.%Y %H:%M", errors="coerce")
        result = pd.DataFrame({
            "datum": datetime_col.dt.date,
            "cas": datetime_col.dt.time.astype("string"),
            "restaurace": raw["Restaurace"],
            "id_zakaznika": raw["ID_customer"],
            "osoby": raw["Osoby"],
            "stoly": raw["Stoly"],
            "segment": raw["Klub"],
            "status": raw["Status"],
            "jazyk": pd.NA,
        })
    elif {"Datum a čas", "Osoby", "Stoly", "Stav", "Klub", "ID_customer"}.issubset(columns):
        datetime_col = pd.to_datetime(raw["Datum a čas"], format="%d.%m.%Y %H:%M", errors="coerce")
        result = pd.DataFrame({
            "datum": datetime_col.dt.date,
            "cas": datetime_col.dt.time.astype("string"),
            "restaurace": "V Zátiší",
            "id_zakaznika": raw["ID_customer"],
            "osoby": raw["Osoby"],
            "stoly": raw["Stoly"],
            "segment": raw["Klub"],
            "status": raw["Stav"],
            "jazyk": pd.NA,
        })
    elif {"Datum a čas", "Osoby", "ID"}.issubset(columns):
        datetime_col = pd.to_datetime(raw["Datum a čas"], format="%d.%m.%Y %H:%M", errors="coerce")
        result = pd.DataFrame({
            "datum": datetime_col.dt.date,
            "cas": datetime_col.dt.time.astype("string"),
            "restaurace": "V Zátiší",
            "id_zakaznika": raw["ID"],
            "osoby": raw["Osoby"],
            "stoly": pd.NA,
            "segment": pd.NA,
            "status": pd.NA,
            "jazyk": raw["Jazyk"] if "Jazyk" in raw.columns else pd.NA,
        })
    elif {"Datum a čas", "Osoby", "ID klíč", "Jazyk"}.issubset(columns):
        datetime_col = pd.to_datetime(raw["Datum a čas"], format="%d.%m.%Y %H:%M", errors="coerce")
        result = pd.DataFrame({
            "datum": datetime_col.dt.date,
            "cas": datetime_col.dt.time.astype("string"),
            "restaurace": "Mlýnec",
            "id_zakaznika": raw["ID klíč"],
            "osoby": raw["Osoby"],
            "stoly": pd.NA,
            "segment": pd.NA,
            "status": pd.NA,
            "jazyk": raw["Jazyk"],
        })
    else:
        raise ValueError("Unknown reservation schema.")

    return clean_reservations(result)


def clean_reservations(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy().replace("", pd.NA)

    df["id_zakaznika"] = pd.to_numeric(df["id_zakaznika"], errors="coerce").astype("Int64").astype("string")
    df["osoby"] = pd.to_numeric(df["osoby"], errors="coerce").astype("Int64")

    for column in ["cas", "restaurace", "stoly", "segment", "status", "jazyk"]:
        df[column] = df[column].astype("string").str.strip()

    df["segment"] = df["segment"].replace({
        "Ano": "club_old",
        "Yes": "club_old",
        "Self-checked Member": "self checked member",
    })

    df = df.reset_index(drop=True)
    df["source_row_number"] = df.index + 1
    df["row_hash"] = df.apply(create_row_hash, axis=1)
    return df


def create_row_hash(row: pd.Series) -> str:
    values = [
        row.get("source_row_number"),
        row.get("datum"),
        row.get("cas"),
        row.get("restaurace"),
        row.get("id_zakaznika"),
        row.get("osoby"),
    ]
    raw_key = "|".join("" if pd.isna(value) else str(value) for value in values)
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
