from datetime import datetime
from pathlib import Path
import warnings

import joblib
import pandas as pd

from src.database.connection import PROJECT_DIR, connect
from src.database.schema import initialize_schema


MODELS_DIR = PROJECT_DIR / "models"
CLUB_MODEL_FILE = "churn_model_club_random_forest.joblib"
NONCLUB_MODEL_FILE = "churn_model_nonclub_random_forest.joblib"

MODEL_VERSION = "legacy_split_random_forest_feature_adapter_v1"


def load_model_bundle(filename: str) -> dict:
    path = MODELS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Model file does not exist: {path}")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return joblib.load(path)


def create_churn_segment(churn_risk: pd.Series) -> pd.Series:
    return pd.cut(
        churn_risk,
        bins=[-0.01, 0.33, 0.66, 1.0],
        labels=["nízké riziko", "střední riziko", "vysoké riziko"],
    ).astype("string")


def safe_divide(numerator, denominator) -> float:
    if pd.isna(numerator) or pd.isna(denominator) or denominator == 0:
        return 0.0
    return float(numerator) / float(denominator)


def days_between(later, earlier) -> pd.Series:
    later = pd.to_datetime(later, errors="coerce")
    earlier = pd.to_datetime(earlier, errors="coerce")
    return (later.dt.normalize() - earlier.dt.normalize()).dt.days


def visit_time_hour(value) -> int:
    mapping = {
        "morning": 9,
        "lunch": 12,
        "afternoon": 16,
        "dinner": 19,
        "late": 22,
    }
    return mapping.get(str(value), 0)


def visit_time_for_legacy(value) -> str:
    mapping = {
        "morning": "rano",
        "lunch": "obed",
        "afternoon": "odpoledne",
        "dinner": "vecere",
        "late": "pozdni_vecer",
    }
    return mapping.get(str(value), "nezname")


def prepare_base_scoring_frame(features: pd.DataFrame) -> pd.DataFrame:
    warnings.simplefilter("ignore", pd.errors.PerformanceWarning)
    df = features.copy()
    output = pd.DataFrame(index=df.index)

    output["id_zakaznika"] = df["customer_id"].astype("string")
    output["je_v_klubu"] = df["is_club_member"].map({True: "ano", False: "ne"}).fillna("ne")
    output["segment"] = df["club_segment"].fillna(df["customer_segment_type"]).fillna("unknown")
    output["oblibena_restaurace"] = df["favorite_restaurant"].fillna("unknown")
    output["oblibeny_casovy_usek"] = df["favorite_visit_time"].apply(visit_time_for_legacy)

    output["pocet_rezervaci"] = df["reservation_count"].fillna(0)
    output["prumer_osob"] = df["avg_party_size"].fillna(0)
    output["max_osob"] = df["avg_party_size"].fillna(0)
    output["dny_od_posledni_rezervace"] = df["days_since_last_reservation"].fillna(9999)
    output["delka_vztahu_dny"] = days_between(df["feature_date"], df["first_seen_at"]).fillna(0)
    output["pocet_rezervaci_30d"] = df["reservation_count_30d"].fillna(0)
    output["pocet_rezervaci_90d"] = df["reservation_count_90d"].fillna(0)
    output["pocet_rezervaci_180d"] = df["reservation_count_180d"].fillna(0)
    output["pocet_rezervaci_365d"] = df["reservation_count_365d"].fillna(0)

    favorite_time = df["favorite_visit_time"].fillna("unknown")
    has_reservation = df["reservation_count"].fillna(0) > 0
    output["prumerna_hodina_rezervace"] = favorite_time.apply(visit_time_hour)
    output["std_hodina_rezervace"] = 0
    output["pocet_casovych_useku"] = has_reservation.astype(int)
    output["podil_obed"] = ((favorite_time == "lunch") & has_reservation).astype(float)
    output["podil_odpoledne"] = ((favorite_time == "afternoon") & has_reservation).astype(float)
    output["podil_vecere"] = ((favorite_time == "dinner") & has_reservation).astype(float)
    output["podil_rano"] = ((favorite_time == "morning") & has_reservation).astype(float)
    output["podil_pozdni_vecer"] = ((favorite_time == "late") & has_reservation).astype(float)
    output["podil_noc"] = 0.0
    output["podil_oblibeneho_casoveho_useku"] = has_reservation.astype(float)

    output["pocet_uctu"] = df["order_count"].fillna(0)
    output["celkova_utrata"] = df["total_spend"].fillna(0)
    output["prumerna_utrata_na_ucet"] = df["avg_spend_per_order"].fillna(0)
    output["median_utrata_na_ucet"] = df["avg_spend_per_order"].fillna(0)
    output["max_utrata_na_ucet"] = df["avg_spend_per_order"].fillna(0)
    output["prumerna_utrata_na_osobu"] = df["avg_spend_per_cover"].fillna(0)
    output["pocet_objednanych_polozek"] = df["order_item_count"].fillna(0)
    output["prumer_polozek_na_ucet"] = [
        safe_divide(items, orders)
        for items, orders in zip(output["pocet_objednanych_polozek"], output["pocet_uctu"])
    ]
    output["median_polozek_na_ucet"] = output["prumer_polozek_na_ucet"]
    output["prumer_kategorii_na_ucet"] = (df["top_item_category"].notna() & (output["pocet_uctu"] > 0)).astype(float)
    output["prumerna_utrata_polozka"] = [
        safe_divide(spend, items)
        for spend, items in zip(output["celkova_utrata"], output["pocet_objednanych_polozek"])
    ]
    output["median_utrata_polozka"] = output["prumerna_utrata_polozka"]
    output["pocet_kategorii_polozek"] = (df["top_item_category"].notna() & (output["pocet_objednanych_polozek"] > 0)).astype(int)
    output["nejcastejsi_kategorie_polozky"] = df["top_item_category"].fillna("nezname")
    output["oblibeny_jazyk"] = "unknown"
    output["oblibeny_typ_navstevy"] = "unknown"

    item_count = df["order_item_count"].fillna(0)
    known_item_shares = 0
    item_share_map = {
        "podil_obj_brunch": "brunch_item_count",
        "podil_obj_lunch_obed": "lunch_item_count",
        "podil_obj_vino_ostatni": "wine_item_count",
        "podil_obj_kava": "coffee_item_count",
        "podil_obj_dezert": "dessert_item_count",
        "podil_obj_voda": "water_item_count",
    }
    for output_column, source_column in item_share_map.items():
        output[output_column] = [
            safe_divide(value, total)
            for value, total in zip(df[source_column].fillna(0), item_count)
        ]
        known_item_shares = known_item_shares + output[output_column]

    zero_item_share_columns = [
        "podil_obj_brunch_napoje",
        "podil_obj_caj",
        "podil_obj_degustacni_menu",
        "podil_obj_destilat_liker",
        "podil_obj_detske",
        "podil_obj_festival_menu",
        "podil_obj_hlavni_maso",
        "podil_obj_hlavni_ryba_morske_plody",
        "podil_obj_hlavni_veget_priloha",
        "podil_obj_juice",
        "podil_obj_koktejl",
        "podil_obj_menu_obecne",
        "podil_obj_napojovy_balicek",
        "podil_obj_nealko",
        "podil_obj_ostatni",
        "podil_obj_ostatni_jidlo",
        "podil_obj_ostatni_napoje",
        "podil_obj_pivo",
        "podil_obj_polevka",
        "podil_obj_predkrm",
        "podil_obj_servis_voucher_doplatek",
        "podil_obj_vinne_parovani",
        "podil_obj_vino_bile",
        "podil_obj_vino_cervene",
        "podil_obj_vino_rose_oranzove",
        "podil_obj_vino_sumive",
    ]
    for column in zero_item_share_columns:
        output[column] = 0.0

    output["podil_obj_nezname"] = [
        max(0.0, 1.0 - share) if total > 0 else 0.0
        for share, total in zip(known_item_shares, item_count)
    ]

    for column in [col.replace("podil_obj_", "podil_utrata_") for col in item_share_map]:
        source = column.replace("podil_utrata_", "podil_obj_")
        output[column] = output[source]
    for column in [col.replace("podil_obj_", "podil_utrata_") for col in zero_item_share_columns]:
        output[column] = 0.0
    output["podil_utrata_nezname"] = output["podil_obj_nezname"]

    output["pocet_emailu"] = df["email_send_count"].fillna(0)
    output["pocet_kampani"] = df["email_campaign_count"].fillna(0)
    output["dny_od_posledniho_emailu"] = days_between(df["feature_date"], df["last_email_send_date"]).fillna(9999)
    output["pocet_email_reakci"] = df["email_response_count"].fillna(0)
    output["pocet_typu_reakci"] = (
        (df["email_read_count"].fillna(0) > 0).astype(int)
        + (df["email_click_count"].fillna(0) > 0).astype(int)
        + (df["email_unsubscribe_count"].fillna(0) > 0).astype(int)
        + (df["email_spam_report_count"].fillna(0) > 0).astype(int)
    )
    output["email_response_botclick"] = 0
    output["email_response_botread"] = 0
    output["email_response_click"] = df["email_click_count"].fillna(0)
    output["email_response_preview"] = 0
    output["email_response_read"] = df["email_read_count"].fillna(0)
    output["email_response_spam_report"] = df["email_spam_report_count"].fillna(0)
    output["email_response_timeout-unsubscribe"] = 0
    output["email_response_unsubscribe"] = df["email_unsubscribe_count"].fillna(0)
    output["dny_od_posledni_email_reakce"] = days_between(df["feature_date"], df["last_email_response_date"]).fillna(9999)
    output["pocet_bounce"] = df["email_bounce_count"].fillna(0)
    output["pocet_bounce_kategorii"] = (df["email_bounce_count"].fillna(0) > 0).astype(int)
    output["nejcastejsi_bounce"] = output["pocet_bounce"].apply(lambda value: "unknown" if value > 0 else "none")

    return output


def ensure_model_columns(df: pd.DataFrame, model_bundle: dict) -> pd.DataFrame:
    output = df.copy()
    numeric_columns = set(model_bundle.get("numeric_columns", []))
    categorical_columns = set(model_bundle.get("categorical_columns", []))

    for column in model_bundle["input_columns"]:
        if column not in output.columns:
            output[column] = 0 if column in numeric_columns else "unknown"

    for column in numeric_columns:
        if column in output.columns:
            output[column] = pd.to_numeric(output[column], errors="coerce").fillna(0)

    for column in categorical_columns:
        if column in output.columns:
            output[column] = output[column].fillna("unknown").astype("string")

    return output


def score_group(df: pd.DataFrame, model_bundle: dict, model_name: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    scoring_frame = ensure_model_columns(df, model_bundle)
    x = scoring_frame[model_bundle["input_columns"]].copy()
    probability_return = model_bundle["pipeline"].predict_proba(x)[:, 1]

    return pd.DataFrame({
        "id_zakaznika": df["id_zakaznika"].astype("string"),
        "model_pouzity": model_name,
        "churn_risk": 1 - probability_return,
        "pravdepodobnost_navratu": probability_return,
        "je_v_klubu": df["je_v_klubu"],
    })


def score_customers_from_features() -> dict:
    loaded_at = datetime.now()
    score_date = loaded_at.date()

    club_bundle = load_model_bundle(CLUB_MODEL_FILE)
    nonclub_bundle = load_model_bundle(NONCLUB_MODEL_FILE)

    with connect() as connection:
        initialize_schema(connection)
        features = connection.execute("SELECT * FROM features_customer_current").fetchdf()

        if features.empty:
            raise ValueError("features_customer_current is empty; cannot score customers.")

        scoring_data = prepare_base_scoring_frame(features)
        club_df = scoring_data[scoring_data["je_v_klubu"] == "ano"].copy()
        nonclub_df = scoring_data[scoring_data["je_v_klubu"] != "ano"].copy()

        scored_parts = [
            score_group(club_df, club_bundle, "club"),
            score_group(nonclub_df, nonclub_bundle, "nonclub"),
        ]
        scores = pd.concat([part for part in scored_parts if not part.empty], ignore_index=True)
        scores["churn_segment"] = create_churn_segment(scores["churn_risk"])
        scores["score_date"] = score_date
        scores["model_version"] = MODEL_VERSION
        scores["loaded_at"] = loaded_at

        output = scores[[
            "id_zakaznika",
            "model_pouzity",
            "churn_risk",
            "pravdepodobnost_navratu",
            "churn_segment",
            "je_v_klubu",
            "score_date",
            "model_version",
            "loaded_at",
        ]].sort_values(
            by=["churn_risk", "id_zakaznika"],
            ascending=[False, True],
        )

        connection.execute("DELETE FROM ml_customer_churn_scores")
        connection.register("scores_df", output)
        connection.execute(
            """
            INSERT INTO ml_customer_churn_scores (
                id_zakaznika,
                model_pouzity,
                churn_risk,
                pravdepodobnost_navratu,
                churn_segment,
                je_v_klubu,
                score_date,
                model_version,
                loaded_at
            )
            SELECT
                id_zakaznika,
                model_pouzity,
                churn_risk,
                pravdepodobnost_navratu,
                churn_segment,
                je_v_klubu,
                score_date,
                model_version,
                loaded_at
            FROM scores_df
            """
        )
        connection.unregister("scores_df")

    return {
        "score_rows": len(output),
        "club_rows": len(club_df),
        "nonclub_rows": len(nonclub_df),
        "model_version": MODEL_VERSION,
        "score_date": str(score_date),
    }


def main() -> None:
    result = score_customers_from_features()
    print("=" * 80)
    print("CUSTOMERS SCORED FROM FEATURE LAYER")
    print("=" * 80)
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
