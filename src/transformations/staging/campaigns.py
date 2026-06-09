import hashlib

import pandas as pd


def to_int(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def to_float(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype("string").str.replace(",", ".", regex=False), errors="coerce")


def transform_campaign_details_to_staging(raw: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "campaign_date": pd.to_datetime(raw["DATE"], format="%d.%m.%Y %H:%M", errors="coerce"),
        "campaign_date_only": pd.to_datetime(raw["DATE2"], format="%d.%m.%Y", errors="coerce").dt.date,
        "id_send": raw["ID_SEND"].astype("string").str.strip(),
        "campaign_name": raw["Zdroj.Název"].astype("string").str.strip(),
        "subject": raw["SUBJECT"].astype("string").str.strip(),
        "sender": raw["FROM"].astype("string").str.strip(),
        "send_count": to_int(raw["SEND_COUNT"]),
        "delivered_count": to_int(raw["DELIVERED_COUNT"]),
        "read_count": to_int(raw["READ_COUNT"]),
        "read_count_u": to_int(raw["READ_COUNT_U"]),
        "click_count": to_int(raw["CLICK_COUNT"]),
        "click_count_u": to_int(raw["CLICK_COUNT_U"]),
        "click_rate": to_float(raw["CLICK_RATE"]),
        "click_rate2": to_float(raw["CLICK_RATE2"]),
        "unsubscribe_count": to_int(raw["UNSUBSCRIBE"]),
        "spam_report_count": to_int(raw["SPAM_REPORT"]),
    })

    df = df.reset_index(drop=True)
    df["source_row_number"] = df.index + 1
    df["row_hash"] = df.apply(create_row_hash, axis=1)
    return df


def create_row_hash(row: pd.Series) -> str:
    values = [
        row.get("source_row_number"),
        row.get("id_send"),
        row.get("campaign_date"),
        row.get("subject"),
    ]
    raw_key = "|".join("" if pd.isna(value) else str(value) for value in values)
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

