from datetime import datetime

import pandas as pd

from src.database.connection import connect
from src.database.schema import initialize_schema


MART_TABLE = "mart_customer_marketing"


def get_value(row, column: str, default=None):
    if column not in row.index:
        return default

    value = row[column]
    if pd.isna(value):
        return default

    return value


def safe_share(numerator, denominator) -> float:
    if pd.isna(denominator) or denominator == 0:
        return 0.0
    if pd.isna(numerator):
        return 0.0
    return float(numerator) / float(denominator)


def visit_time_for_app(value) -> str:
    mapping = {
        "morning": "rano",
        "lunch": "obed",
        "afternoon": "odpoledne",
        "dinner": "vecere",
        "late": "vecere",
    }
    return mapping.get(str(value), "nezname")


def club_flag(row) -> str:
    return "ano" if bool(get_value(row, "is_club_member", False)) else "ne"


def display_segment(row) -> str:
    if bool(get_value(row, "is_club_member", False)):
        return get_value(row, "club_segment", None) or "club"

    segment_type = get_value(row, "customer_segment_type", "unknown")
    if segment_type == "private":
        return "private"
    if segment_type == "local":
        return "local"
    if segment_type == "other_known":
        return "known_nonclub"
    return "unknown"


def get_campaign_segment(row) -> str:
    is_club = bool(get_value(row, "is_club_member", False))
    reservation_count = get_value(row, "reservation_count", 0) or 0
    item_count = get_value(row, "order_item_count", 0) or 0

    brunch_share = safe_share(get_value(row, "brunch_item_count", 0), item_count)
    lunch_share = safe_share(get_value(row, "lunch_item_count", 0), item_count)
    wine_share = safe_share(get_value(row, "wine_item_count", 0), item_count)
    coffee_dessert_share = safe_share(
        (get_value(row, "coffee_item_count", 0) or 0) + (get_value(row, "dessert_item_count", 0) or 0),
        item_count,
    )
    top_category = get_value(row, "top_item_category", "")
    visit_time = visit_time_for_app(get_value(row, "favorite_visit_time", "unknown"))

    if is_club or item_count > 0:
        if brunch_share >= 0.25 or top_category == "brunch":
            return "brunch"
        if lunch_share >= 0.25 or top_category == "lunch":
            return "lunch"
        if wine_share >= 0.20 or top_category == "wine":
            return "vino"
        if coffee_dessert_share >= 0.30 or top_category in {"coffee", "dessert"}:
            return "kava_dezert"

    if not is_club and reservation_count <= 1:
        return "neklubovy_jednorazovy"

    if visit_time == "obed":
        return "obed"
    if visit_time == "vecere":
        return "vecere"
    if visit_time == "odpoledne":
        return "odpoledni_navsteva"

    return "obecna_reaktivace"


def get_campaign_subsegment(row, campaign_segment: str) -> str:
    is_club = bool(get_value(row, "is_club_member", False))
    reservation_count = get_value(row, "reservation_count", 0) or 0
    days_since = get_value(row, "days_since_last_reservation", None)
    restaurant = get_value(row, "favorite_restaurant", "")
    visit_time = visit_time_for_app(get_value(row, "favorite_visit_time", "unknown"))

    if campaign_segment == "neklubovy_jednorazovy":
        if visit_time == "vecere":
            return "jednorázový večerní zákazník"
        if visit_time == "obed":
            return "jednorázový obědový zákazník"
        if visit_time == "odpoledne":
            return "jednorázový odpolední zákazník"
        return "jednorázový zákazník bez jasného času"

    if not is_club and reservation_count >= 2:
        if visit_time == "vecere":
            return "opakovaný neklubový večerní zákazník"
        if visit_time == "obed":
            return "opakovaný neklubový obědový zákazník"
        if visit_time == "odpoledne":
            return "opakovaný neklubový odpolední zákazník"
        return "opakovaný neklubový zákazník"

    if is_club:
        if days_since is not None and days_since <= 60:
            return "aktivní klubový zákazník"
        if days_since is not None and days_since <= 180:
            return "klubový zákazník k udržení"
        return "klubový zákazník k reaktivaci"

    if restaurant:
        return f"zákazník restaurace {restaurant}"

    return "obecný zákazník"


def get_campaign_topic(segment: str) -> str:
    mapping = {
        "brunch": "Brunch nabídka",
        "lunch": "Obědové menu",
        "vino": "Vinná nabídka",
        "kava_dezert": "Káva a dezert",
        "neklubovy_jednorazovy": "Připomenutí restaurace",
        "obed": "Obědová návštěva",
        "vecere": "Večerní návštěva",
        "odpoledni_navsteva": "Odpolední návštěva",
        "obecna_reaktivace": "Obecná reaktivační kampaň",
    }
    return mapping.get(segment, "Obecná reaktivační kampaň")


def get_contact_priority(row) -> str:
    churn_segment = get_value(row, "churn_segment", "")
    is_club = bool(get_value(row, "is_club_member", False))
    reservation_count = get_value(row, "reservation_count", 0) or 0
    total_spend = get_value(row, "total_spend", 0) or 0
    days_since = get_value(row, "days_since_last_reservation", None)

    if churn_segment == "vysoké riziko" and is_club and total_spend > 30000:
        return "velmi vysoká"
    if churn_segment == "vysoké riziko" and is_club:
        return "vysoká"
    if churn_segment == "vysoké riziko" and reservation_count >= 2:
        return "vysoká"
    if churn_segment == "vysoké riziko" and days_since is not None and days_since <= 365:
        return "střední"
    if churn_segment == "vysoké riziko":
        return "nižší"
    if churn_segment == "střední riziko":
        return "nižší"
    return "nízká"


def get_email_suppression_reason(row) -> str:
    if (get_value(row, "email_spam_report_count", 0) or 0) > 0:
        return "spam_report"
    if (get_value(row, "email_unsubscribe_count", 0) or 0) > 0:
        return "unsubscribe"
    if (get_value(row, "email_bounce_count", 0) or 0) > 0:
        return "bounce"
    return "allowed"


def email_marketing_allowed(row) -> bool:
    return get_email_suppression_reason(row) == "allowed"


def get_personalization_reason(row, campaign_segment: str) -> str:
    restaurant = get_value(row, "favorite_restaurant", "restaurace")
    reservation_count = int(get_value(row, "reservation_count", 0) or 0)
    days_since = get_value(row, "days_since_last_reservation", None)
    visit_time = visit_time_for_app(get_value(row, "favorite_visit_time", "unknown"))
    top_category = get_value(row, "top_item_category", None)

    if campaign_segment == "brunch":
        return "Zákazník často objednává brunchové položky."
    if campaign_segment == "lunch":
        return "Zákazník často využívá obědové menu."
    if campaign_segment == "vino":
        return "Zákazník má vyšší podíl objednávek vína."
    if campaign_segment == "kava_dezert":
        return "Zákazník často objednává kávu nebo dezerty."
    if campaign_segment == "neklubovy_jednorazovy":
        return "Zákazník měl jednu návštěvu a není v klubu."
    if campaign_segment == "obed":
        return "Zákazník nejčastěji chodí v obědovém čase."
    if campaign_segment == "vecere":
        return "Zákazník nejčastěji chodí večer."
    if campaign_segment == "odpoledni_navsteva":
        return "Zákazník nejčastěji chodí odpoledne."
    if days_since is not None:
        return f"Zákazník má {reservation_count} rezervací a poslední návštěva byla před {int(days_since)} dny."
    if top_category:
        return f"Nejčastější objednávková kategorie zákazníka je {top_category}."
    if visit_time != "nezname":
        return f"Zákazník má historii návštěv v čase: {visit_time}."
    return f"Zákazník má historii návštěv v restauraci {restaurant}."


def get_recommended_action(row, campaign_segment: str, campaign_subsegment: str) -> str:
    churn_segment = get_value(row, "churn_segment", "")
    is_club = bool(get_value(row, "is_club_member", False))
    topic = get_campaign_topic(campaign_segment)

    if churn_segment == "vysoké riziko" and is_club:
        return f"Poslat retenční personalizovanou kampaň: {topic}."
    if churn_segment == "vysoké riziko" and not is_club:
        if campaign_subsegment == "jednorázový večerní zákazník":
            return "Poslat reaktivační večerní pozvánku."
        if campaign_subsegment == "jednorázový obědový zákazník":
            return "Poslat reaktivační pozvánku na obědové menu."
        if campaign_subsegment == "jednorázový odpolední zákazník":
            return "Poslat reaktivační pozvánku na odpolední návštěvu."
        return f"Poslat reaktivační pozvánku: {topic}."
    if churn_segment == "střední riziko":
        return f"Poslat personalizovaný newsletter: {topic}."
    if churn_segment == "nízké riziko":
        return "Neposílat slevovou retenci, stačí běžná udržovací komunikace."
    return f"Poslat obecnou personalizovanou komunikaci: {topic}."


def get_email_angle(row, campaign_segment: str, campaign_subsegment: str) -> str:
    restaurant = get_value(row, "favorite_restaurant", None) or "naše restaurace"

    if campaign_subsegment == "jednorázový večerní zákazník":
        return f"Připomenutí večerní návštěvy v restauraci {restaurant}"
    if campaign_subsegment == "jednorázový obědový zákazník":
        return f"Pozvánka na obědové menu v restauraci {restaurant}"
    if campaign_subsegment == "jednorázový odpolední zákazník":
        return f"Pozvánka na odpolední návštěvu v restauraci {restaurant}"
    if campaign_segment == "brunch":
        return f"Pozvánka na brunch v restauraci {restaurant}"
    if campaign_segment in {"lunch", "obed"}:
        return f"Nové obědové menu v restauraci {restaurant}"
    if campaign_segment == "vino":
        return f"Vinné párování a výběr vín v restauraci {restaurant}"
    if campaign_segment == "kava_dezert":
        return f"Káva a dezert v restauraci {restaurant}"
    if campaign_segment == "vecere":
        return f"Pozvánka na večerní návštěvu v restauraci {restaurant}"
    if campaign_segment == "neklubovy_jednorazovy":
        return f"Připomenutí návštěvy restaurace {restaurant}"
    return f"Personalizovaná pozvánka do restaurace {restaurant}"


def build_marketing_mart() -> int:
    loaded_at = datetime.now()

    with connect() as connection:
        initialize_schema(connection)
        connection.execute(f"DROP TABLE IF EXISTS {MART_TABLE}")
        initialize_schema(connection)
        df = connection.execute(
            """
            WITH latest_email AS (
                SELECT
                    customer_id,
                    message_date AS latest_email_datetime,
                    CAST(message_date AS DATE) AS latest_email_date,
                    campaign_name AS posledni_email_kampan,
                    subject AS posledni_email_predmet
                FROM (
                    SELECT
                        customer_id,
                        message_date,
                        campaign_name,
                        subject,
                        row_number() OVER (
                            PARTITION BY customer_id
                            ORDER BY message_date DESC NULLS LAST
                        ) AS rn
                    FROM core_email_sends
                    WHERE customer_id IS NOT NULL
                      AND message_date IS NOT NULL
                )
                WHERE rn = 1
            ),
            campaign_activity AS (
                SELECT
                    le.customer_id,
                    count(DISTINCT r.reservation_id) AS pocet_rezervaci_po_poslednim_emailu,
                    count(DISTINCT o.order_id) AS pocet_navstev_po_poslednim_emailu
                FROM latest_email le
                LEFT JOIN core_reservations r
                    ON le.customer_id = r.customer_id
                   AND r.reservation_date > le.latest_email_date
                   AND coalesce(r.reservation_status, '') NOT IN ('Cekaci listina', 'Čekací listina', 'Nedorazil')
                LEFT JOIN core_orders o
                    ON le.customer_id = o.customer_id
                   AND o.order_date > le.latest_email_date
                GROUP BY le.customer_id
            ),
            legacy_ml_target AS (
                SELECT
                    future.customer_id,
                    count(*) AS pocet_budoucich_rezervaci
                FROM core_reservations future
                INNER JOIN (
                    SELECT DISTINCT customer_id
                    FROM core_reservations
                    WHERE reservation_date <= DATE '2025-10-01'
                ) history
                    ON future.customer_id = history.customer_id
                WHERE future.reservation_date > DATE '2025-10-01'
                  AND future.reservation_date <= DATE '2026-03-30'
                GROUP BY future.customer_id
            )
            SELECT
                s.id_zakaznika,
                s.model_pouzity,
                s.churn_risk,
                s.pravdepodobnost_navratu,
                s.churn_segment,
                f.feature_date,
                f.first_seen_at,
                f.last_seen_at,
                f.is_club_member,
                f.club_segment,
                f.customer_segment_type,
                f.is_local_prospect,
                f.first_reservation_date,
                f.favorite_restaurant,
                f.favorite_visit_time,
                f.last_reservation_date,
                f.days_since_last_reservation,
                f.reservation_request_count,
                f.reservation_count,
                f.reservation_count_30d,
                f.reservation_count_90d,
                f.reservation_count_180d,
                f.reservation_count_365d,
                f.waitlist_reservation_count,
                f.completed_reservation_count,
                f.cancelled_or_no_show_reservation_count,
                f.total_party_size,
                f.avg_party_size,
                f.first_order_date,
                f.last_order_date,
                f.days_since_last_order,
                f.total_spend,
                f.order_count,
                f.order_count_30d,
                f.order_count_90d,
                f.order_count_180d,
                f.order_count_365d,
                f.avg_spend_per_order,
                f.total_covers,
                f.avg_spend_per_cover,
                f.order_item_count,
                f.brunch_item_count,
                f.lunch_item_count,
                f.wine_item_count,
                f.coffee_item_count,
                f.dessert_item_count,
                f.water_item_count,
                f.top_item_category,
                f.email_send_count,
                f.email_campaign_count,
                f.last_email_send_date,
                f.email_response_count,
                f.email_read_count,
                f.email_click_count,
                f.email_unsubscribe_count,
                f.email_spam_report_count,
                f.last_email_response_date,
                f.email_response_rate,
                f.email_click_rate,
                f.email_bounce_rate,
                f.email_bounce_count,
                le.latest_email_date,
                le.posledni_email_kampan,
                le.posledni_email_predmet,
                coalesce(lt.pocet_budoucich_rezervaci, 0) AS pocet_budoucich_rezervaci,
                CASE WHEN lt.customer_id IS NULL THEN false ELSE true END AS vratil_se,
                coalesce(ca.pocet_rezervaci_po_poslednim_emailu, 0) AS pocet_rezervaci_po_poslednim_emailu,
                coalesce(ca.pocet_navstev_po_poslednim_emailu, 0) AS pocet_navstev_po_poslednim_emailu,
                CASE
                    WHEN le.customer_id IS NULL THEN false
                    WHEN coalesce(ca.pocet_rezervaci_po_poslednim_emailu, 0) + coalesce(ca.pocet_navstev_po_poslednim_emailu, 0) > 0 THEN true
                    ELSE false
                END AS vratil_se_po_poslednim_emailu
            FROM ml_customer_churn_scores s
            LEFT JOIN features_customer_current f
                ON s.id_zakaznika = f.customer_id
            LEFT JOIN latest_email le
                ON s.id_zakaznika = le.customer_id
            LEFT JOIN campaign_activity ca
                ON s.id_zakaznika = ca.customer_id
            LEFT JOIN legacy_ml_target lt
                ON s.id_zakaznika = lt.customer_id
            """
        ).fetchdf()

        if df.empty:
            return 0

        df["kampanovy_segment"] = df.apply(get_campaign_segment, axis=1)
        df["podsegment_kampane"] = df.apply(
            lambda row: get_campaign_subsegment(row, row["kampanovy_segment"]),
            axis=1,
        )
        df["tema_kampane"] = df["kampanovy_segment"].apply(get_campaign_topic)
        df["emailovy_uhel"] = df.apply(
            lambda row: get_email_angle(row, row["kampanovy_segment"], row["podsegment_kampane"]),
            axis=1,
        )
        df["doporucena_akce"] = df.apply(
            lambda row: get_recommended_action(row, row["kampanovy_segment"], row["podsegment_kampane"]),
            axis=1,
        )
        df["personalizacni_duvod"] = df.apply(
            lambda row: get_personalization_reason(row, row["kampanovy_segment"]),
            axis=1,
        )
        df["priorita_kontaktu"] = df.apply(get_contact_priority, axis=1)

        output = pd.DataFrame({
            "id_zakaznika": df["id_zakaznika"].astype("string"),
            "model_pouzity": df["model_pouzity"],
            "churn_risk": df["churn_risk"],
            "pravdepodobnost_navratu": df["pravdepodobnost_navratu"],
            "churn_segment": df["churn_segment"],
            "priorita_kontaktu": df["priorita_kontaktu"],
            "kampanovy_segment": df["kampanovy_segment"],
            "podsegment_kampane": df["podsegment_kampane"],
            "tema_kampane": df["tema_kampane"],
            "emailovy_uhel": df["emailovy_uhel"],
            "doporucena_akce": df["doporucena_akce"],
            "personalizacni_duvod": df["personalizacni_duvod"],
            "je_v_klubu": df.apply(club_flag, axis=1),
            "segment": df.apply(display_segment, axis=1),
            "oblibena_restaurace": df["favorite_restaurant"],
            "oblibeny_casovy_usek": df["favorite_visit_time"].apply(visit_time_for_app),
            "posledni_rezervace": df["last_reservation_date"],
            "dny_od_posledni_rezervace": df["days_since_last_reservation"],
            "pocet_rezervacnich_pozadavku": df["reservation_request_count"].fillna(0),
            "pocet_rezervaci": df["reservation_count"].fillna(0),
            "pocet_rezervaci_30d": df["reservation_count_30d"].fillna(0),
            "pocet_rezervaci_90d": df["reservation_count_90d"].fillna(0),
            "pocet_rezervaci_180d": df["reservation_count_180d"].fillna(0),
            "pocet_rezervaci_365d": df["reservation_count_365d"].fillna(0),
            "cekaci_listina_rezervace": df["waitlist_reservation_count"].fillna(0),
            "dokoncene_rezervace": df["completed_reservation_count"].fillna(0),
            "zrusene_nebo_nedorazil": df["cancelled_or_no_show_reservation_count"].fillna(0),
            "celkovy_pocet_osob": df["total_party_size"].fillna(0),
            "prumerna_velikost_skupiny": df["avg_party_size"],
            "prvni_objednavka": df["first_order_date"],
            "posledni_objednavka": df["last_order_date"],
            "dny_od_posledni_objednavky": df["days_since_last_order"],
            "pocet_uctu": df["order_count"].fillna(0),
            "pocet_uctu_90d": df["order_count_90d"].fillna(0),
            "celkova_utrata": df["total_spend"].fillna(0),
            "prumerna_utrata_na_ucet": df["avg_spend_per_order"],
            "prumerna_utrata_na_osobu": df["avg_spend_per_cover"],
            "pocet_objednanych_polozek": df["order_item_count"].fillna(0),
            "brunch_polozky": df["brunch_item_count"].fillna(0),
            "lunch_polozky": df["lunch_item_count"].fillna(0),
            "vino_polozky": df["wine_item_count"].fillna(0),
            "kava_polozky": df["coffee_item_count"].fillna(0),
            "dezert_polozky": df["dessert_item_count"].fillna(0),
            "voda_polozky": df["water_item_count"].fillna(0),
            "nejcastejsi_kategorie_polozky": df["top_item_category"],
            "pocet_emailu": df["email_send_count"].fillna(0),
            "pocet_kampani": df["email_campaign_count"].fillna(0),
            "posledni_email": df["latest_email_date"].combine_first(df["last_email_send_date"]),
            "posledni_email_kampan": df["posledni_email_kampan"],
            "posledni_email_predmet": df["posledni_email_predmet"],
            "posledni_email_utm_kampan": pd.NA,
            "pocet_email_reakci": df["email_response_count"].fillna(0),
            "pocet_email_read": df["email_read_count"].fillna(0),
            "pocet_email_click": df["email_click_count"].fillna(0),
            "pocet_email_unsubscribe": df["email_unsubscribe_count"].fillna(0),
            "pocet_email_spam_report": df["email_spam_report_count"].fillna(0),
            "pocet_bounce": df["email_bounce_count"].fillna(0),
            "email_marketing_allowed": df.apply(email_marketing_allowed, axis=1),
            "email_suppression_reason": df.apply(get_email_suppression_reason, axis=1),
            "posledni_email_reakce": df["last_email_response_date"],
            "email_response_rate": df["email_response_rate"],
            "email_click_rate": df["email_click_rate"],
            "email_bounce_rate": df["email_bounce_rate"],
            "vratil_se": df["vratil_se"].fillna(False),
            "pocet_budoucich_rezervaci": df["pocet_budoucich_rezervaci"].fillna(0),
            "vratil_se_po_poslednim_emailu": df["vratil_se_po_poslednim_emailu"].fillna(False),
            "pocet_rezervaci_po_poslednim_emailu": df["pocet_rezervaci_po_poslednim_emailu"].fillna(0),
            "pocet_navstev_po_poslednim_emailu": df["pocet_navstev_po_poslednim_emailu"].fillna(0),
            "customer_segment_type": df["customer_segment_type"],
            "is_local_prospect": df["is_local_prospect"].fillna(False),
            "feature_date": df["feature_date"],
            "loaded_at": loaded_at,
        })

        priority_order = {
            "velmi vysoká": 1,
            "vysoká": 2,
            "střední": 3,
            "nižší": 4,
            "nízká": 5,
        }
        output["priorita_sort"] = output["priorita_kontaktu"].map(priority_order).fillna(99)
        output = output.sort_values(
            by=["priorita_sort", "churn_risk", "id_zakaznika"],
            ascending=[True, False, True],
        ).drop(columns=["priorita_sort"]).reset_index(drop=True)

        connection.register("mart_customer_marketing_df", output)
        columns = list(output.columns)
        column_sql = ", ".join(columns)
        connection.execute(
            f"INSERT INTO {MART_TABLE} ({column_sql}) SELECT {column_sql} FROM mart_customer_marketing_df"
        )
        connection.unregister("mart_customer_marketing_df")

    return len(output)


def main() -> None:
    count = build_marketing_mart()
    print("=" * 80)
    print("MARKETING MART BUILT")
    print("=" * 80)
    print(f"{MART_TABLE}: {count}")


if __name__ == "__main__":
    main()
