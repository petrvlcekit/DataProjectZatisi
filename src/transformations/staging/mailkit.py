import hashlib

import pandas as pd


def get_optional(raw: pd.DataFrame, column: str):
    if column in raw.columns:
        return raw[column]
    return pd.Series([pd.NA] * len(raw), index=raw.index)


def parse_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, format="%d.%m.%Y %H:%M", errors="coerce")


def to_string_column(series) -> pd.Series:
    if isinstance(series, pd.Series):
        return series.astype("string").str.strip()
    return pd.Series([pd.NA])


def get_customer_id(raw: pd.DataFrame):
    if "id_customer" in raw.columns:
        return raw["id_customer"]
    if "ID_customer" in raw.columns:
        return raw["ID_customer"]
    return get_optional(raw, "id_customer")


def transform_mailkit_sends_to_staging(raw: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "message_date": parse_datetime(raw["message_date"]),
        "date_sent": parse_datetime(raw["date_sent"]),
        "email_date": parse_datetime(get_optional(raw, "email_date")),
        "id_zakaznika": get_customer_id(raw),
        "id_send": raw["ID_send"],
        "id_email": raw["ID_email"],
        "id_message": raw["ID_message"],
        "id_send_message": raw["ID_send_message"],
        "campaign_name": raw["campaign_name"],
        "subject": raw["subject"],
        "message_status": get_optional(raw, "message_status"),
        "s_country": get_optional(raw, "s_country"),
        "s_city": get_optional(raw, "s_city"),
        "country": get_optional(raw, "country"),
        "city": get_optional(raw, "city"),
    })
    return finalize(df, ["id_send", "id_email", "id_zakaznika"])


def transform_mailkit_responses_to_staging(raw: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "event_date": parse_datetime(raw["date"]),
        "id_zakaznika": get_customer_id(raw),
        "event_type": raw["type"],
        "link_type": raw["link_type"],
        "campaign_name": get_optional(raw, "campaign_name"),
        "subject": get_optional(raw, "subject"),
        "id_send": raw["ID_send"],
        "id_email": raw["ID_email"],
        "id_message": raw["ID_message"],
        "id_send_message": raw["ID_send_message"],
        "id_url": raw["ID_url"],
        "id_log": raw["ID_log"],
        "link_text": get_optional(raw, "link_text"),
        "link_url": get_optional(raw, "link_url"),
        "country": get_optional(raw, "country"),
        "city": get_optional(raw, "city"),
    })
    return finalize(df, ["id_send", "id_email", "id_log", "event_date"])


def transform_mailkit_bounces_to_staging(raw: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "id_zakaznika": get_customer_id(raw),
        "id_send": raw["ID_SEND"],
        "id_send_message": raw["ID_SEND_MESSGE"],
        "id_email": raw["ID_EMAIL"],
        "id_message": raw["ID_MESSAGE"],
        "id_undelivered_log": raw["ID_UNDELIVERED_LOG"],
        "recipient_status": raw["RECIPIENT_STATUS"],
        "bounce_cat": raw["BOUNCE_CAT"],
        "status": raw["STATUS"],
        "campaign_name": raw["CAMPAIGN_NAME"],
        "subject": raw["SUBJECT"],
        "text_status": raw["TEXT_STATUS"],
        "remote_mta": get_optional(raw, "REMOTE_MTA"),
    })
    return finalize(df, ["id_send", "id_email", "id_undelivered_log"])


def finalize(df: pd.DataFrame, hash_columns: list[str]) -> pd.DataFrame:
    df = df.copy().replace("", pd.NA)

    for column in df.columns:
        if not pd.api.types.is_datetime64_any_dtype(df[column]):
            df[column] = df[column].astype("string").str.strip()

    df = df.reset_index(drop=True)
    df["source_row_number"] = df.index + 1
    df["row_hash"] = df.apply(lambda row: create_row_hash(row, hash_columns), axis=1)
    return df


def create_row_hash(row: pd.Series, hash_columns: list[str]) -> str:
    values = [row.get("source_row_number")] + [row.get(column) for column in hash_columns]
    raw_key = "|".join("" if pd.isna(value) else str(value) for value in values)
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
