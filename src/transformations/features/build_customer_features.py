from datetime import datetime

import pandas as pd

from src.database.connection import connect
from src.database.schema import initialize_schema


FEATURE_TABLE = "features_customer_current"


def safe_divide(numerator, denominator):
    if pd.isna(denominator) or denominator == 0:
        return pd.NA
    return numerator / denominator


def safe_rate(numerator, denominator):
    value = safe_divide(numerator, denominator)
    if pd.isna(value):
        return pd.NA
    return min(value, 1)


def coalesce_numeric(df: pd.DataFrame, columns: list[str], value=0) -> pd.DataFrame:
    for column in columns:
        if column in df.columns:
            df[column] = df[column].fillna(value)
    return df


def get_feature_date(connection) -> pd.Timestamp:
    result = connection.execute(
        """
        SELECT max(event_date) AS feature_date
        FROM (
            SELECT max(reservation_date) AS event_date FROM core_reservations
            UNION ALL
            SELECT max(order_date) AS event_date FROM core_orders
            UNION ALL
            SELECT CAST(max(message_date) AS DATE) AS event_date FROM core_email_sends
            UNION ALL
            SELECT CAST(max(event_date) AS DATE) AS event_date FROM core_email_responses
        )
        """
    ).fetchone()[0]

    if result is None:
        return pd.Timestamp(datetime.now().date())

    return pd.Timestamp(result)


def classify_visit_time(value) -> str:
    if pd.isna(value):
        return "unknown"

    parsed = pd.to_datetime(str(value), errors="coerce")
    if pd.isna(parsed):
        return "unknown"

    hour = parsed.hour
    if hour < 11:
        return "morning"
    if hour < 15:
        return "lunch"
    if hour < 18:
        return "afternoon"
    if hour < 22:
        return "dinner"
    return "late"


def classify_item_category(item_name) -> str:
    if pd.isna(item_name):
        return "other"

    value = str(item_name).lower()

    if "brunch" in value:
        return "brunch"
    if "lunch" in value or "oběd" in value or "obed" in value:
        return "lunch"
    if "víno" in value or "vino" in value or "wine" in value or "champagne" in value:
        return "wine"
    if "espresso" in value or "káva" in value or "kava" in value or "cappuccino" in value:
        return "coffee"
    if "dezert" in value or "dessert" in value or "pannacotta" in value:
        return "dessert"
    if "voda" in value or "purezza" in value or "perliv" in value or "neperliv" in value:
        return "water"
    if "degust" in value or "tasting" in value:
        return "tasting"

    return "other"


def most_common_value(df: pd.DataFrame, group_col: str, value_col: str, output_col: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=[group_col, output_col])

    tmp = df[[group_col, value_col]].dropna()
    if tmp.empty:
        return pd.DataFrame(columns=[group_col, output_col])

    result = (
        tmp.groupby([group_col, value_col])
        .size()
        .reset_index(name="count")
        .sort_values([group_col, "count", value_col], ascending=[True, False, True])
        .drop_duplicates(subset=[group_col])
        [[group_col, value_col]]
        .rename(columns={value_col: output_col})
    )
    return result


def build_reservation_features(connection, feature_date: pd.Timestamp) -> pd.DataFrame:
    reservations = connection.execute(
        """
        SELECT customer_id, reservation_date, reservation_time, restaurant_name,
               party_size, reservation_status
        FROM core_reservations
        WHERE customer_id IS NOT NULL
        """
    ).fetchdf()

    if reservations.empty:
        return pd.DataFrame(columns=["customer_id"])

    reservations["reservation_date"] = pd.to_datetime(reservations["reservation_date"], errors="coerce")
    reservations["party_size"] = pd.to_numeric(reservations["party_size"], errors="coerce").fillna(0)
    reservations["visit_time"] = reservations["reservation_time"].apply(classify_visit_time)
    status = reservations["reservation_status"].fillna("").astype(str).str.lower()
    reservations["is_completed"] = status.str.contains("completed|zaplaceno|confirmed|potvrzeno|seated", regex=True)
    reservations["is_cancelled_or_no_show"] = status.str.contains("nedorazil|no.show|cancel", regex=True)
    reservations["is_waitlist"] = status.str.contains("čekací|cekaci|waitlist", regex=True)
    reservations["is_analytical_reservation"] = ~(
        reservations["is_waitlist"] | reservations["is_cancelled_or_no_show"]
    )

    for days in [30, 90, 180, 365]:
        reservations[f"in_{days}d"] = (
            reservations["is_analytical_reservation"]
            & (reservations["reservation_date"] >= (feature_date - pd.Timedelta(days=days)))
        )

    all_status_counts = reservations.groupby("customer_id").agg(
        reservation_request_count=("reservation_date", "count"),
        waitlist_reservation_count=("is_waitlist", "sum"),
        completed_reservation_count=("is_completed", "sum"),
        cancelled_or_no_show_reservation_count=("is_cancelled_or_no_show", "sum"),
    ).reset_index()

    analytical = reservations[reservations["is_analytical_reservation"]].copy()

    if analytical.empty:
        return all_status_counts

    grouped = analytical.groupby("customer_id").agg(
        first_reservation_date=("reservation_date", "min"),
        last_reservation_date=("reservation_date", "max"),
        reservation_count=("reservation_date", "count"),
        reservation_count_30d=("in_30d", "sum"),
        reservation_count_90d=("in_90d", "sum"),
        reservation_count_180d=("in_180d", "sum"),
        reservation_count_365d=("in_365d", "sum"),
        total_party_size=("party_size", "sum"),
        avg_party_size=("party_size", "mean"),
    ).reset_index()

    grouped["days_since_last_reservation"] = (
        feature_date.normalize() - grouped["last_reservation_date"].dt.normalize()
    ).dt.days

    restaurant = most_common_value(analytical, "customer_id", "restaurant_name", "favorite_restaurant")
    visit_time = most_common_value(analytical, "customer_id", "visit_time", "favorite_visit_time")

    return (
        all_status_counts
        .merge(grouped, on="customer_id", how="left")
        .merge(restaurant, on="customer_id", how="left")
        .merge(visit_time, on="customer_id", how="left")
    )


def build_order_features(connection, feature_date: pd.Timestamp) -> pd.DataFrame:
    orders = connection.execute(
        """
        SELECT customer_id, order_date, covers, total_amount,
               restaurant_name, visit_time_bucket
        FROM core_orders
        WHERE customer_id IS NOT NULL
        """
    ).fetchdf()

    if orders.empty:
        return pd.DataFrame(columns=["customer_id"])

    orders["order_date"] = pd.to_datetime(orders["order_date"], errors="coerce")
    orders["covers"] = pd.to_numeric(orders["covers"], errors="coerce").fillna(0)
    orders["total_amount"] = pd.to_numeric(orders["total_amount"], errors="coerce").fillna(0)

    for days in [30, 90, 180, 365]:
        orders[f"in_{days}d"] = orders["order_date"] >= (feature_date - pd.Timedelta(days=days))

    grouped = orders.groupby("customer_id").agg(
        first_order_date=("order_date", "min"),
        last_order_date=("order_date", "max"),
        order_count=("order_date", "count"),
        order_count_30d=("in_30d", "sum"),
        order_count_90d=("in_90d", "sum"),
        order_count_180d=("in_180d", "sum"),
        order_count_365d=("in_365d", "sum"),
        total_spend=("total_amount", "sum"),
        avg_spend_per_order=("total_amount", "mean"),
        total_covers=("covers", "sum"),
    ).reset_index()

    grouped["days_since_last_order"] = (
        feature_date.normalize() - grouped["last_order_date"].dt.normalize()
    ).dt.days
    grouped["avg_spend_per_cover"] = grouped.apply(
        lambda row: safe_divide(row["total_spend"], row["total_covers"]),
        axis=1,
    )

    restaurant = most_common_value(orders, "customer_id", "restaurant_name", "order_favorite_restaurant")
    visit_time = most_common_value(orders, "customer_id", "visit_time_bucket", "order_favorite_visit_time")

    return (
        grouped
        .merge(restaurant, on="customer_id", how="left")
        .merge(visit_time, on="customer_id", how="left")
    )


def build_order_item_features(connection) -> pd.DataFrame:
    items = connection.execute(
        """
        SELECT customer_id, item_name
        FROM core_order_items
        WHERE customer_id IS NOT NULL
        """
    ).fetchdf()

    if items.empty:
        return pd.DataFrame(columns=["customer_id"])

    items["item_category"] = items["item_name"].apply(classify_item_category)

    grouped = items.groupby("customer_id").agg(
        order_item_count=("item_category", "count"),
        brunch_item_count=("item_category", lambda values: (values == "brunch").sum()),
        lunch_item_count=("item_category", lambda values: (values == "lunch").sum()),
        wine_item_count=("item_category", lambda values: (values == "wine").sum()),
        coffee_item_count=("item_category", lambda values: (values == "coffee").sum()),
        dessert_item_count=("item_category", lambda values: (values == "dessert").sum()),
        water_item_count=("item_category", lambda values: (values == "water").sum()),
    ).reset_index()

    top_category = most_common_value(items, "customer_id", "item_category", "top_item_category")
    return grouped.merge(top_category, on="customer_id", how="left")


def build_email_features(connection) -> pd.DataFrame:
    sends = connection.execute(
        """
        SELECT customer_id, campaign_id, message_date
        FROM core_email_sends
        WHERE customer_id IS NOT NULL
        """
    ).fetchdf()
    responses = connection.execute(
        """
        SELECT customer_id, event_type, event_date
        FROM core_email_responses
        WHERE customer_id IS NOT NULL
        """
    ).fetchdf()
    bounces = connection.execute(
        """
        SELECT customer_id, email_bounce_id
        FROM core_email_bounces
        WHERE customer_id IS NOT NULL
        """
    ).fetchdf()

    frames = []

    if not sends.empty:
        sends["message_date"] = pd.to_datetime(sends["message_date"], errors="coerce")
        send_features = sends.groupby("customer_id").agg(
            email_send_count=("campaign_id", "count"),
            email_campaign_count=("campaign_id", "nunique"),
            last_email_send_date=("message_date", "max"),
        ).reset_index()
        frames.append(send_features)

    if not responses.empty:
        responses["event_date"] = pd.to_datetime(responses["event_date"], errors="coerce")
        event_type = responses["event_type"].fillna("").astype(str).str.lower()
        responses["is_read"] = event_type.isin(["read", "preview"])
        responses["is_click"] = event_type.eq("click")
        responses["is_unsubscribe"] = event_type.str.contains("unsubscribe", regex=False)
        responses["is_spam_report"] = event_type.eq("spam_report")
        response_features = responses.groupby("customer_id").agg(
            email_response_count=("event_type", "count"),
            email_read_count=("is_read", "sum"),
            email_click_count=("is_click", "sum"),
            email_unsubscribe_count=("is_unsubscribe", "sum"),
            email_spam_report_count=("is_spam_report", "sum"),
            last_email_response_date=("event_date", "max"),
        ).reset_index()
        frames.append(response_features)

    if not bounces.empty:
        bounce_features = bounces.groupby("customer_id").agg(
            email_bounce_count=("email_bounce_id", "count"),
        ).reset_index()
        frames.append(bounce_features)

    if not frames:
        return pd.DataFrame(columns=["customer_id"])

    features = frames[0]
    for frame in frames[1:]:
        features = features.merge(frame, on="customer_id", how="outer")

    return features


def build_customer_features() -> int:
    # Current snapshot only: one feature row per current core customer.
    # Historical training snapshots for the future ML rebuild should live in a
    # separate feature table, not by overloading this UI-facing current table.
    generated_at = datetime.now()

    with connect() as connection:
        initialize_schema(connection)
        feature_date = get_feature_date(connection)

        customers = connection.execute("SELECT * FROM core_customers").fetchdf()
        if customers.empty:
            return 0

        features = customers[[
            "customer_id",
            "is_club_member",
            "club_segment",
            "customer_segment_type",
            "is_local_prospect",
            "first_seen_at",
            "last_seen_at",
        ]].copy()
        features["feature_date"] = feature_date.date()

        for frame in [
            build_reservation_features(connection, feature_date),
            build_order_features(connection, feature_date),
            build_order_item_features(connection),
            build_email_features(connection),
        ]:
            features = features.merge(frame, on="customer_id", how="left")

        if "order_favorite_restaurant" in features.columns:
            if "favorite_restaurant" not in features.columns:
                features["favorite_restaurant"] = pd.NA
            features["favorite_restaurant"] = features["favorite_restaurant"].fillna(
                features["order_favorite_restaurant"]
            )
        if "order_favorite_visit_time" in features.columns:
            if "favorite_visit_time" not in features.columns:
                features["favorite_visit_time"] = pd.NA
            features["favorite_visit_time"] = features["favorite_visit_time"].fillna(
                features["order_favorite_visit_time"]
            )

        count_columns = [
            "reservation_request_count",
            "reservation_count",
            "reservation_count_30d",
            "reservation_count_90d",
            "reservation_count_180d",
            "reservation_count_365d",
            "waitlist_reservation_count",
            "completed_reservation_count",
            "cancelled_or_no_show_reservation_count",
            "total_party_size",
            "order_count",
            "order_count_30d",
            "order_count_90d",
            "order_count_180d",
            "order_count_365d",
            "total_covers",
            "order_item_count",
            "brunch_item_count",
            "lunch_item_count",
            "wine_item_count",
            "coffee_item_count",
            "dessert_item_count",
            "water_item_count",
            "email_send_count",
            "email_campaign_count",
            "email_response_count",
            "email_read_count",
            "email_click_count",
            "email_unsubscribe_count",
            "email_spam_report_count",
            "email_bounce_count",
        ]
        features = coalesce_numeric(features, count_columns, 0)
        features["total_spend"] = features["total_spend"].fillna(0)

        features["email_response_rate"] = features.apply(
            lambda row: safe_rate(row["email_response_count"], row["email_send_count"]),
            axis=1,
        )
        features["email_click_rate"] = features.apply(
            lambda row: safe_rate(row["email_click_count"], row["email_send_count"]),
            axis=1,
        )
        features["email_bounce_rate"] = features.apply(
            lambda row: safe_rate(row["email_bounce_count"], row["email_send_count"]),
            axis=1,
        )
        features["generated_at"] = generated_at

        output_columns = [
            "customer_id",
            "feature_date",
            "is_club_member",
            "club_segment",
            "customer_segment_type",
            "is_local_prospect",
            "first_seen_at",
            "last_seen_at",
            "first_reservation_date",
            "last_reservation_date",
            "days_since_last_reservation",
            "reservation_request_count",
            "reservation_count",
            "reservation_count_30d",
            "reservation_count_90d",
            "reservation_count_180d",
            "reservation_count_365d",
            "waitlist_reservation_count",
            "completed_reservation_count",
            "cancelled_or_no_show_reservation_count",
            "total_party_size",
            "avg_party_size",
            "favorite_restaurant",
            "favorite_visit_time",
            "first_order_date",
            "last_order_date",
            "days_since_last_order",
            "order_count",
            "order_count_30d",
            "order_count_90d",
            "order_count_180d",
            "order_count_365d",
            "total_spend",
            "avg_spend_per_order",
            "total_covers",
            "avg_spend_per_cover",
            "order_item_count",
            "brunch_item_count",
            "lunch_item_count",
            "wine_item_count",
            "coffee_item_count",
            "dessert_item_count",
            "water_item_count",
            "top_item_category",
            "email_send_count",
            "email_campaign_count",
            "last_email_send_date",
            "email_response_count",
            "email_read_count",
            "email_click_count",
            "email_unsubscribe_count",
            "email_spam_report_count",
            "email_bounce_count",
            "last_email_response_date",
            "email_response_rate",
            "email_click_rate",
            "email_bounce_rate",
            "generated_at",
        ]

        output = features[output_columns]

        connection.execute(f"DROP TABLE IF EXISTS {FEATURE_TABLE}")
        initialize_schema(connection)
        connection.register("features_customer_current_df", output)
        connection.execute(f"INSERT INTO {FEATURE_TABLE} SELECT * FROM features_customer_current_df")
        connection.unregister("features_customer_current_df")

    return len(output)


def main() -> None:
    count = build_customer_features()
    print("=" * 80)
    print("CUSTOMER FEATURE LAYER BUILT")
    print("=" * 80)
    print(f"{FEATURE_TABLE}: {count}")


if __name__ == "__main__":
    main()
