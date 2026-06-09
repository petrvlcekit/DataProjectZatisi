from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

SCORES_FILE = "customer_churn_scores.csv"


def read_csv(filename: str) -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / filename,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def main() -> None:
    path = PROCESSED_DIR / SCORES_FILE

    if not path.exists():
        print(f"❌ Soubor neexistuje: {path}")
        print("Nejdřív spusť: python src/score_customers.py")
        return

    df = read_csv(SCORES_FILE)

    print("=" * 80)
    print("KONTROLA CUSTOMER CHURN SCORES")
    print("=" * 80)

    print(f"Soubor: {path}")
    print(f"Počet zákazníků: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")

    print("\nSloupce:")
    print(list(df.columns))

    print("\nKontrola důležitých sloupců:")

    important_columns = [
        "id_zakaznika",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "je_v_klubu",
        "segment",
        "oblibena_restaurace",
    ]

    for col in important_columns:
        if col not in df.columns:
            print(f"❌ {col}: chybí")
            continue

        missing = df[col].isna().sum()
        if missing == 0:
            print(f"✅ {col}: bez chybějících hodnot")
        else:
            print(f"⚠️ {col}: chybějící hodnoty = {missing}")

    print("\nKontrola rozsahu pravděpodobností:")

    for col in ["churn_risk", "pravdepodobnost_navratu"]:
        if col in df.columns:
            invalid = df[(df[col] < 0) | (df[col] > 1)]

            if len(invalid) == 0:
                print(f"✅ {col}: všechny hodnoty jsou v rozsahu 0–1")
            else:
                print(f"❌ {col}: mimo rozsah 0–1 je {len(invalid)} řádků")

            print(df[col].describe())

    print("\nKontrola vztahu churn_risk + pravdepodobnost_navratu:")

    if {"churn_risk", "pravdepodobnost_navratu"}.issubset(df.columns):
        diff = (df["churn_risk"] + df["pravdepodobnost_navratu"] - 1).abs()
        max_diff = diff.max()

        if max_diff < 0.000001:
            print("✅ churn_risk + pravdepodobnost_navratu = 1")
        else:
            print(f"⚠️ Maximální odchylka: {max_diff}")

    print("\nRozdělení churn segmentů:")
    if "churn_segment" in df.columns:
        print(df["churn_segment"].value_counts(dropna=False))

    print("\nTop 20 nejrizikovějších zákazníků:")
    columns_to_show = [
        "id_zakaznika",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "je_v_klubu",
        "segment",
        "oblibena_restaurace",
    ]

    columns_to_show = [col for col in columns_to_show if col in df.columns]
    print(df[columns_to_show].head(20))

    print("\nTop 20 nejméně rizikových zákazníků:")
    print(df[columns_to_show].tail(20))

    print("\nPočet zákazníků podle klubu:")
    if "je_v_klubu" in df.columns:
        print(df["je_v_klubu"].value_counts(dropna=False))

    print("\nTop segmenty:")
    if "segment" in df.columns:
        print(df["segment"].value_counts(dropna=False).head(30))


if __name__ == "__main__":
    main()