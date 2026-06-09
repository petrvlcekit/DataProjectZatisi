# LEGACY / ONE-TIME MIGRATION SCRIPT
# This script bootstrapped DuckDB from old CSV outputs during the transition
# from the original demo to the current database-backed architecture.
#
# It is archived intentionally and is not part of the current runtime path.
# Current runtime flow:
#   src.pipelines.run_local_refresh
#     -> core
#     -> features_customer_current
#     -> score_customers_from_features.py
#     -> mart_customer_marketing

from datetime import datetime, date
from pathlib import Path

import pandas as pd

from src.database.connection import connect, PROJECT_DIR, DEFAULT_DATABASE_PATH
from src.database.schema import initialize_schema


PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
APP_EXPORT_FILE = PROCESSED_DIR / "customer_app_export.csv"
SCORES_FILE = PROCESSED_DIR / "customer_churn_scores_split.csv"


def read_processed_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    return pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False,
    )


def normalize_common_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "id_zakaznika" in df.columns:
        df["id_zakaznika"] = df["id_zakaznika"].astype("string")

    if "posledni_rezervace" in df.columns:
        df["posledni_rezervace"] = pd.to_datetime(
            df["posledni_rezervace"],
            errors="coerce",
        ).dt.date

    for column in [
        "churn_risk",
        "pravdepodobnost_navratu",
        "celkova_utrata",
    ]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    for column in [
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
    ]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce").astype("Int64")

    return df


def bootstrap_scores(connection) -> int:
    scores = normalize_common_columns(read_processed_csv(SCORES_FILE))

    loaded_at = datetime.now()
    score_date = date.today()

    output = pd.DataFrame({
        "id_zakaznika": scores["id_zakaznika"],
        "model_pouzity": scores.get("model_pouzity"),
        "churn_risk": scores.get("churn_risk"),
        "pravdepodobnost_navratu": scores.get("pravdepodobnost_navratu"),
        "churn_segment": scores.get("churn_segment"),
        "je_v_klubu": scores.get("je_v_klubu"),
        "score_date": score_date,
        "model_version": "legacy_demo",
        "loaded_at": loaded_at,
    })

    connection.execute("DELETE FROM ml_customer_churn_scores")
    connection.register("scores_df", output)
    connection.execute("INSERT INTO ml_customer_churn_scores SELECT * FROM scores_df")
    connection.unregister("scores_df")

    return len(output)


def bootstrap_marketing_mart(connection) -> int:
    app_export = normalize_common_columns(read_processed_csv(APP_EXPORT_FILE))

    loaded_at = datetime.now()

    recommended_action_column = (
        "doporučená_akce"
        if "doporučená_akce" in app_export.columns
        else "doporucena_akce"
    )

    output = pd.DataFrame({
        "id_zakaznika": app_export["id_zakaznika"],
        "model_pouzity": app_export.get("model_pouzity"),
        "churn_risk": app_export.get("churn_risk"),
        "pravdepodobnost_navratu": app_export.get("pravdepodobnost_navratu"),
        "churn_segment": app_export.get("churn_segment"),
        "priorita_kontaktu": app_export.get("priorita_kontaktu"),
        "kampanovy_segment": app_export.get("kampanovy_segment"),
        "podsegment_kampane": app_export.get("podsegment_kampane"),
        "tema_kampane": app_export.get("tema_kampane"),
        "emailovy_uhel": app_export.get("emailovy_uhel"),
        "doporucena_akce": app_export.get(recommended_action_column),
        "personalizacni_duvod": app_export.get("personalizacni_duvod"),
        "je_v_klubu": app_export.get("je_v_klubu"),
        "segment": app_export.get("segment"),
        "oblibena_restaurace": app_export.get("oblibena_restaurace"),
        "oblibeny_casovy_usek": app_export.get("oblibeny_casovy_usek"),
        "posledni_rezervace": app_export.get("posledni_rezervace"),
        "dny_od_posledni_rezervace": app_export.get("dny_od_posledni_rezervace"),
        "pocet_rezervaci": app_export.get("pocet_rezervaci"),
        "celkova_utrata": app_export.get("celkova_utrata"),
        "loaded_at": loaded_at,
    })

    connection.execute("DELETE FROM mart_customer_marketing")
    connection.register("mart_df", output)
    columns = list(output.columns)
    column_sql = ", ".join(columns)
    connection.execute(
        f"INSERT INTO mart_customer_marketing ({column_sql}) SELECT {column_sql} FROM mart_df"
    )
    connection.unregister("mart_df")

    return len(output)


def main() -> None:
    with connect() as connection:
        initialize_schema(connection)
        score_rows = bootstrap_scores(connection)
        mart_rows = bootstrap_marketing_mart(connection)

    print(f"Bootstrapped local database: {DEFAULT_DATABASE_PATH}")
    print(f"Loaded score rows: {score_rows}")
    print(f"Loaded marketing mart rows: {mart_rows}")


if __name__ == "__main__":
    main()
