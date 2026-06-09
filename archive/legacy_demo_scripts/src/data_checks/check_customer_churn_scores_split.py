from pathlib import Path
import pandas as pd
import numpy as np


PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

SCORES_FILE = "customer_churn_scores_split.csv"


def load_scores() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / SCORES_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def main() -> None:
    path = PROCESSED_DIR / SCORES_FILE

    print("=" * 80)
    print("KONTROLA CUSTOMER CHURN SCORES SPLIT")
    print("=" * 80)

    if not path.exists():
        raise FileNotFoundError(f"Soubor neexistuje: {path}")

    scores = load_scores()

    print()
    print(f"Soubor: {path}")
    print(f"Počet řádků: {len(scores)}")
    print(f"Počet sloupců: {scores.shape[1]}")

    required_columns = [
        "id_zakaznika",
        "model_pouzity",
        "pravdepodobnost_navratu",
        "churn_risk",
        "churn_segment",
        "je_v_klubu",
    ]

    print()
    print("Kontrola povinných sloupců:")
    missing_columns = [col for col in required_columns if col not in scores.columns]

    if missing_columns:
        print(f"❌ Chybí sloupce: {missing_columns}")
    else:
        print("✅ Všechny povinné sloupce existují.")

    print()
    print("Kontrola duplicit zákazníků:")
    duplicate_count = scores["id_zakaznika"].duplicated().sum()

    if duplicate_count == 0:
        print("✅ Každý zákazník je v souboru právě jednou.")
    else:
        print(f"❌ Počet duplicitních zákazníků: {duplicate_count}")

    print()
    print("Kontrola pravděpodobností v intervalu 0 až 1:")

    probability_checks = {
        "pravdepodobnost_navratu": scores["pravdepodobnost_navratu"].between(0, 1).all(),
        "churn_risk": scores["churn_risk"].between(0, 1).all(),
    }

    for col, ok in probability_checks.items():
        if ok:
            print(f"✅ {col} je v intervalu 0 až 1.")
        else:
            print(f"❌ {col} obsahuje hodnoty mimo interval 0 až 1.")

    print()
    print("Kontrola vztahu churn_risk + pravdepodobnost_navratu = 1:")
    diff = (
        scores["churn_risk"]
        + scores["pravdepodobnost_navratu"]
        - 1
    ).abs()

    max_diff = diff.max()

    if max_diff < 1e-8:
        print("✅ Součet sedí.")
    else:
        print(f"❌ Maximální odchylka: {max_diff}")

    print()
    print("Kontrola správného modelu podle klubu:")

    club_wrong = scores[
        (scores["je_v_klubu"] == "ano")
        & (scores["model_pouzity"] != "club")
    ]

    nonclub_wrong = scores[
        (scores["je_v_klubu"] == "ne")
        & (scores["model_pouzity"] != "nonclub")
    ]

    if len(club_wrong) == 0:
        print("✅ Všichni kluboví zákazníci mají model_pouzity = club.")
    else:
        print(f"❌ Špatně scoreovaní kluboví zákazníci: {len(club_wrong)}")

    if len(nonclub_wrong) == 0:
        print("✅ Všichni nekluboví zákazníci mají model_pouzity = nonclub.")
    else:
        print(f"❌ Špatně scoreovaní nekluboví zákazníci: {len(nonclub_wrong)}")

    print()
    print("Distribuce podle použitého modelu:")
    print(scores["model_pouzity"].value_counts(dropna=False))

    print()
    print("Distribuce churn segmentů:")
    print(scores["churn_segment"].value_counts(dropna=False))

    print()
    print("Distribuce churn segmentů podle modelu:")
    print(pd.crosstab(scores["model_pouzity"], scores["churn_segment"]))

    print()
    print("Popis pravděpodobností:")
    print(scores[["pravdepodobnost_navratu", "churn_risk"]].describe())

    print()
    print("Top 10 nejrizikovějších zákazníků:")
    columns_to_show = [
        "id_zakaznika",
        "model_pouzity",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "je_v_klubu",
        "segment",
        "oblibena_restaurace",
        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "celkova_utrata",
    ]

    columns_to_show = [col for col in columns_to_show if col in scores.columns]

    print(scores[columns_to_show].head(10).to_string(index=False))

    print()
    print("Hotovo.")


if __name__ == "__main__":
    main()