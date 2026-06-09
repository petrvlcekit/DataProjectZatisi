from pathlib import Path
import sys

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_DIR / "data" / "warehouse" / "zatisi_analytics.duckdb"


if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


def normalize_app_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "doporučena_akce" in df.columns and "doporučená_akce" not in df.columns:
        df = df.rename(columns={"doporučena_akce": "doporučená_akce"})
    if "doporucena_akce" in df.columns and "doporučená_akce" not in df.columns:
        df = df.rename(columns={"doporucena_akce": "doporučená_akce"})

    if "id_zakaznika" in df.columns:
        df["id_zakaznika"] = df["id_zakaznika"].astype("string")

    for bool_column in ["vratil_se", "vratil_se_po_poslednim_emailu"]:
        if bool_column in df.columns:
            df[bool_column] = (
                df[bool_column]
                .fillna(False)
                .replace({
                    "true": True,
                    "false": False,
                    "True": True,
                    "False": False,
                    "ano": True,
                    "ne": False,
                })
                .astype(bool)
            )

    date_columns = [
        "posledni_rezervace",
        "prvni_objednavka",
        "posledni_objednavka",
        "posledni_email",
        "posledni_email_reakce",
        "feature_date",
    ]
    for column in date_columns:
        if column in df.columns:
            df[column] = pd.to_datetime(df[column], errors="coerce")

    return df


def load_from_database() -> pd.DataFrame:
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"Local database does not exist: {DATABASE_PATH}")

    from src.database.connection import connect

    with connect(DATABASE_PATH) as connection:
        table_exists = connection.execute(
            """
            SELECT count(*)
            FROM information_schema.tables
            WHERE table_name = 'mart_customer_marketing'
            """
        ).fetchone()[0]

        if table_exists == 0:
            raise RuntimeError("Table mart_customer_marketing does not exist.")

        df = connection.execute("SELECT * FROM mart_customer_marketing").fetchdf()

    return normalize_app_dataframe(df)


def load_customer_marketing_data() -> tuple[pd.DataFrame, str]:
    return load_from_database(), "duckdb"
