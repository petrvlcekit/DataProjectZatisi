from datetime import datetime
import hashlib

import pandas as pd

from src.database.connection import connect
from src.database.schema import initialize_schema
from src.transformations.core.customer_segments import (
    choose_best_segment_from_events,
    classify_customer_segment,
)


def make_hash_id(prefix: str, values: list) -> str:
    raw_key = "|".join("" if pd.isna(value) else str(value) for value in values)
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return f"{prefix}_{digest}"


def restaurant_from_source_key(value):
    if pd.isna(value):
        return pd.NA

    normalized = str(value).strip()
    mapping = {
        "121": "V Zátiší",
        "1211": "V Zátiší",
        "123": "Mlýnec",
        "1231": "Mlýnec",
    }
    return mapping.get(normalized, pd.NA)


def visit_time_from_dinner_lunch_key(value):
    if pd.isna(value):
        return "unknown"

    normalized = str(value).strip()
    mapping = {
        "0": "lunch",
        "1": "dinner",
    }
    return mapping.get(normalized, "unknown")


def build_core_customers(connection) -> int:
    now = datetime.now()

    # Customer master is intentionally based only on restaurant activity.
    # Mailkit stays as email enrichment and must not create customers.
    reservations = connection.execute(
        "SELECT id_zakaznika, segment, datum FROM stg_reservations WHERE id_zakaznika IS NOT NULL"
    ).fetchdf()
    orders = connection.execute(
        "SELECT id_zakaznika, segment, datum FROM stg_orders WHERE id_zakaznika IS NOT NULL"
    ).fetchdf()

    frames = []
    for source_name, df in [
        ("reservations", reservations),
        ("orders", orders),
    ]:
        if df.empty:
            continue
        tmp = df.copy()
        tmp["source"] = source_name
        frames.append(tmp)

    if not frames:
        return 0

    all_events = pd.concat(frames, ignore_index=True)
    all_events["id_zakaznika"] = all_events["id_zakaznika"].astype("string")
    all_events["datum"] = pd.to_datetime(all_events["datum"], errors="coerce")

    segment_lookup = (
        all_events
        .groupby("id_zakaznika")
        .apply(lambda group: choose_best_segment_from_events(group[["segment", "datum"]]))
        .reset_index(name="best_segment")
    )

    first_last = all_events.groupby("id_zakaznika").agg(
        first_seen_at=("datum", "min"),
        last_seen_at=("datum", "max"),
    ).reset_index()

    customers = segment_lookup.merge(first_last, on="id_zakaznika", how="left")

    classified = customers["best_segment"].apply(classify_customer_segment).apply(pd.Series)
    customers = pd.concat([customers, classified], axis=1)

    customers["customer_id"] = customers["id_zakaznika"]
    customers["club_status_source"] = "derived_from_staging_segment"
    customers["created_at"] = now
    customers["updated_at"] = now

    output = customers[[
        "customer_id",
        "is_club_member",
        "club_segment",
        "customer_segment_type",
        "is_local_prospect",
        "club_status_source",
        "first_seen_at",
        "last_seen_at",
        "created_at",
        "updated_at",
    ]]

    connection.execute("DELETE FROM core_customers")
    connection.register("core_customers_df", output)
    connection.execute("INSERT INTO core_customers SELECT * FROM core_customers_df")
    connection.unregister("core_customers_df")

    return len(output)


def build_core_reservations(connection) -> int:
    now = datetime.now()
    df = connection.execute("SELECT * FROM stg_reservations").fetchdf()

    if df.empty:
        return 0

    df["reservation_datetime"] = pd.to_datetime(
        df["datum"].astype("string") + " " + df["cas"].fillna("").astype("string"),
        errors="coerce",
    )
    df["reservation_id"] = df.apply(
        lambda row: make_hash_id("reservation", [
            row.get("batch_id"),
            row.get("file_id"),
            row.get("source_row_number"),
            row.get("id_zakaznika"),
            row.get("datum"),
            row.get("cas"),
        ]),
        axis=1,
    )
    df["created_at"] = now

    output = pd.DataFrame({
        "reservation_id": df["reservation_id"],
        "customer_id": df["id_zakaznika"],
        "restaurant_name": df["restaurace"],
        "reservation_datetime": df["reservation_datetime"],
        "reservation_date": df["datum"],
        "reservation_time": df["cas"],
        "party_size": df["osoby"],
        "reservation_status": df["status"],
        "raw_segment": df["segment"],
        "batch_id": df["batch_id"],
        "file_id": df["file_id"],
        "source_row_number": df["source_row_number"],
        "created_at": df["created_at"],
    })

    connection.execute("DELETE FROM core_reservations")
    connection.register("core_reservations_df", output)
    connection.execute("INSERT INTO core_reservations SELECT * FROM core_reservations_df")
    connection.unregister("core_reservations_df")

    return len(output)


def build_core_orders_and_items(connection) -> tuple[int, int]:
    now = datetime.now()
    items = connection.execute("SELECT * FROM stg_orders").fetchdf()

    if items.empty:
        return 0, 0

    items["order_id"] = items.apply(
        lambda row: make_hash_id("order", [
            row.get("id_zakaznika"),
            row.get("datum"),
            row.get("ucet"),
            row.get("source_key"),
        ]),
        axis=1,
    )
    items["order_item_id"] = items.apply(
        lambda row: make_hash_id("order_item", [
            row.get("batch_id"),
            row.get("file_id"),
            row.get("source_row_number"),
            row.get("row_hash"),
        ]),
        axis=1,
    )
    items["created_at"] = now

    orders = items.groupby("order_id").agg(
        customer_id=("id_zakaznika", "first"),
        order_date=("datum", "first"),
        account_number=("ucet", "first"),
        source_key=("source_key", "first"),
        dinner_lunch_key=("obed_vecere", "first"),
        city=("mesto", "first"),
        language=("jazyk", "first"),
        covers=("number_of_covers", "max"),
        total_amount=("utrata", "sum"),
        raw_segment=("segment", "first"),
        batch_id=("batch_id", "first"),
    ).reset_index()
    orders["restaurant_name"] = orders["source_key"].apply(restaurant_from_source_key)
    orders["visit_time_bucket"] = orders["dinner_lunch_key"].apply(visit_time_from_dinner_lunch_key)
    orders["created_at"] = now

    order_items = pd.DataFrame({
        "order_item_id": items["order_item_id"],
        "order_id": items["order_id"],
        "customer_id": items["id_zakaznika"],
        "order_date": items["datum"],
        "item_name": items["polozka"],
        "item_category": pd.NA,
        "amount": items["utrata"],
        "price_category": items["cenova_kategorie"],
        "batch_id": items["batch_id"],
        "file_id": items["file_id"],
        "source_row_number": items["source_row_number"],
        "created_at": items["created_at"],
    })

    connection.execute("DROP TABLE IF EXISTS core_orders")
    connection.execute("DROP TABLE IF EXISTS core_order_items")
    initialize_schema(connection)
    connection.register("core_orders_df", orders)
    connection.register("core_order_items_df", order_items)
    connection.execute("INSERT INTO core_orders SELECT * FROM core_orders_df")
    connection.execute("INSERT INTO core_order_items SELECT * FROM core_order_items_df")
    connection.unregister("core_orders_df")
    connection.unregister("core_order_items_df")

    return len(orders), len(order_items)


def build_core_campaigns(connection) -> int:
    now = datetime.now()
    df = connection.execute("SELECT * FROM stg_campaign_details").fetchdf()

    if df.empty:
        return 0

    df["campaign_id"] = df.apply(
        lambda row: make_hash_id("campaign_ref", [row.get("id_send")]),
        axis=1,
    )
    df["created_at"] = now

    output = pd.DataFrame({
        "campaign_id": df["campaign_id"],
        "id_send": df["id_send"],
        "campaign_name": df["campaign_name"],
        "subject": df["subject"],
        "sender": df["sender"],
        "campaign_date": df["campaign_date"],
        "campaign_date_only": df["campaign_date_only"],
        "send_count": df["send_count"],
        "delivered_count": df["delivered_count"],
        "read_count": df["read_count"],
        "click_count": df["click_count"],
        "unsubscribe_count": df["unsubscribe_count"],
        "spam_report_count": df["spam_report_count"],
        "batch_id": df["batch_id"],
        "file_id": df["file_id"],
        "source_row_number": df["source_row_number"],
        "created_at": df["created_at"],
    })

    connection.execute("DELETE FROM core_campaigns")
    connection.register("core_campaigns_df", output)
    connection.execute("INSERT INTO core_campaigns SELECT * FROM core_campaigns_df")
    connection.unregister("core_campaigns_df")

    return len(output)


def get_send_customer_lookup(connection) -> pd.DataFrame:
    sends = connection.execute(
        """
        SELECT id_send, id_zakaznika
        FROM stg_mailkit_sends
        WHERE id_send IS NOT NULL
          AND id_zakaznika IS NOT NULL
        """
    ).fetchdf()

    if sends.empty:
        return pd.DataFrame(columns=["id_send", "customer_id_from_send"])

    sends["id_send"] = sends["id_send"].astype("string")
    sends["id_zakaznika"] = sends["id_zakaznika"].astype("string")

    return (
        sends
        .drop_duplicates(subset=["id_send"])
        .rename(columns={"id_zakaznika": "customer_id_from_send"})
    )


def add_customer_match(df: pd.DataFrame, send_lookup: pd.DataFrame) -> pd.DataFrame:
    output = df.copy()
    output["id_send"] = output["id_send"].astype("string")

    output = output.merge(send_lookup, on="id_send", how="left")

    direct = output["id_zakaznika"].notna() & (output["id_zakaznika"].astype("string").str.strip() != "")
    lookup = ~direct & output["customer_id_from_send"].notna()

    output["customer_id"] = output["id_zakaznika"]
    output.loc[lookup, "customer_id"] = output.loc[lookup, "customer_id_from_send"]
    output["customer_match_method"] = "unmatched"
    output.loc[direct, "customer_match_method"] = "direct"
    output.loc[lookup, "customer_match_method"] = "id_send_lookup"
    output = output.drop(columns=["customer_id_from_send"])

    return output


def build_core_email_sends(connection) -> int:
    now = datetime.now()
    df = connection.execute("SELECT * FROM stg_mailkit_sends").fetchdf()

    if df.empty:
        return 0

    df["email_send_id"] = df.apply(
        lambda row: make_hash_id("email_send", [
            row.get("batch_id"),
            row.get("file_id"),
            row.get("source_row_number"),
            row.get("id_send"),
            row.get("id_email"),
        ]),
        axis=1,
    )
    df["campaign_id"] = df.apply(
        lambda row: make_hash_id("campaign_ref", [row.get("id_send")]),
        axis=1,
    )
    df["created_at"] = now

    output = pd.DataFrame({
        "email_send_id": df["email_send_id"],
        "customer_id": df["id_zakaznika"],
        "campaign_id": df["campaign_id"],
        "id_send": df["id_send"],
        "id_email": df["id_email"],
        "id_message": df["id_message"],
        "id_send_message": df["id_send_message"],
        "message_date": df["message_date"],
        "date_sent": df["date_sent"],
        "campaign_name": df["campaign_name"],
        "subject": df["subject"],
        "message_status": df["message_status"],
        "country": df["country"].fillna(df["s_country"]),
        "city": df["city"].fillna(df["s_city"]),
        "batch_id": df["batch_id"],
        "file_id": df["file_id"],
        "source_row_number": df["source_row_number"],
        "created_at": df["created_at"],
    })

    connection.execute("DELETE FROM core_email_sends")
    connection.register("core_email_sends_df", output)
    connection.execute("INSERT INTO core_email_sends SELECT * FROM core_email_sends_df")
    connection.unregister("core_email_sends_df")

    return len(output)


def build_core_email_responses(connection) -> int:
    now = datetime.now()
    df = connection.execute("SELECT * FROM stg_mailkit_responses").fetchdf()

    if df.empty:
        return 0

    df = add_customer_match(df, get_send_customer_lookup(connection))
    df["email_response_id"] = df.apply(
        lambda row: make_hash_id("email_response", [
            row.get("batch_id"),
            row.get("file_id"),
            row.get("source_row_number"),
            row.get("id_send"),
            row.get("id_email"),
        ]),
        axis=1,
    )
    df["campaign_id"] = df.apply(
        lambda row: make_hash_id("campaign_ref", [row.get("id_send")]),
        axis=1,
    )
    df["created_at"] = now

    output = pd.DataFrame({
        "email_response_id": df["email_response_id"],
        "customer_id": df["customer_id"],
        "customer_match_method": df["customer_match_method"],
        "campaign_id": df["campaign_id"],
        "id_send": df["id_send"],
        "id_email": df["id_email"],
        "id_message": df["id_message"],
        "id_send_message": df["id_send_message"],
        "event_type": df["event_type"],
        "event_date": df["event_date"],
        "campaign_name": df["campaign_name"],
        "subject": df["subject"],
        "link_type": df["link_type"],
        "link_url": df["link_url"],
        "country": df["country"],
        "city": df["city"],
        "batch_id": df["batch_id"],
        "file_id": df["file_id"],
        "source_row_number": df["source_row_number"],
        "created_at": df["created_at"],
    })

    connection.execute("DELETE FROM core_email_responses")
    connection.register("core_email_responses_df", output)
    connection.execute("INSERT INTO core_email_responses SELECT * FROM core_email_responses_df")
    connection.unregister("core_email_responses_df")

    return len(output)


def build_core_email_bounces(connection) -> int:
    now = datetime.now()
    df = connection.execute("SELECT * FROM stg_mailkit_bounces").fetchdf()

    if df.empty:
        return 0

    df = add_customer_match(df, get_send_customer_lookup(connection))
    df["email_bounce_id"] = df.apply(
        lambda row: make_hash_id("email_bounce", [
            row.get("batch_id"),
            row.get("file_id"),
            row.get("source_row_number"),
            row.get("id_send"),
            row.get("id_email"),
        ]),
        axis=1,
    )
    df["campaign_id"] = df.apply(
        lambda row: make_hash_id("campaign_ref", [row.get("id_send")]),
        axis=1,
    )
    df["created_at"] = now

    output = pd.DataFrame({
        "email_bounce_id": df["email_bounce_id"],
        "customer_id": df["customer_id"],
        "customer_match_method": df["customer_match_method"],
        "campaign_id": df["campaign_id"],
        "id_send": df["id_send"],
        "id_send_message": df["id_send_message"],
        "id_email": df["id_email"],
        "id_message": df["id_message"],
        "recipient_status": df["recipient_status"],
        "bounce_cat": df["bounce_cat"],
        "status": df["status"],
        "campaign_name": df["campaign_name"],
        "subject": df["subject"],
        "text_status": df["text_status"],
        "remote_mta": df["remote_mta"],
        "batch_id": df["batch_id"],
        "file_id": df["file_id"],
        "source_row_number": df["source_row_number"],
        "created_at": df["created_at"],
    })

    connection.execute("DELETE FROM core_email_bounces")
    connection.register("core_email_bounces_df", output)
    connection.execute("INSERT INTO core_email_bounces SELECT * FROM core_email_bounces_df")
    connection.unregister("core_email_bounces_df")

    return len(output)


def build_core() -> dict:
    with connect() as connection:
        initialize_schema(connection)
        campaign_count = build_core_campaigns(connection)
        email_send_count = build_core_email_sends(connection)
        email_response_count = build_core_email_responses(connection)
        email_bounce_count = build_core_email_bounces(connection)
        reservation_count = build_core_reservations(connection)
        order_count, order_item_count = build_core_orders_and_items(connection)
        customer_count = build_core_customers(connection)

    return {
        "core_customers": customer_count,
        "core_reservations": reservation_count,
        "core_orders": order_count,
        "core_order_items": order_item_count,
        "core_campaigns": campaign_count,
        "core_email_sends": email_send_count,
        "core_email_responses": email_response_count,
        "core_email_bounces": email_bounce_count,
    }


def main() -> None:
    result = build_core()
    print("=" * 80)
    print("CORE ANALYTICAL LAYER BUILT")
    print("=" * 80)
    for table, count in result.items():
        print(f"{table}: {count}")


if __name__ == "__main__":
    main()
