from pathlib import Path
import pandas as pd
import joblib


# LEGACY / REFERENCE SCRIPT
# Scores the old CSV-based model dataset.
# Not called by the current DuckDB refresh pipeline.
# Current runtime scoring lives in score_customers_from_features.py.

PROJECT_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
MODELS_DIR = PROJECT_DIR / "models"

INPUT_FILE = "customer_model_dataset.csv"
MODEL_FILE = "churn_model_random_forest.joblib"

OUTPUT_FILE = "customer_churn_scores.csv"


def load_dataset() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / INPUT_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def main() -> None:
    dataset_path = PROCESSED_DIR / INPUT_FILE
    model_path = MODELS_DIR / MODEL_FILE

    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset neexistuje: {dataset_path}")

    if not model_path.exists():
        raise FileNotFoundError(f"Model neexistuje: {model_path}")

    df = load_dataset()

    model_bundle = joblib.load(model_path)

    pipeline = model_bundle["pipeline"]
    input_columns = model_bundle["input_columns"]

    missing_columns = [col for col in input_columns if col not in df.columns]

    if missing_columns:
        raise ValueError(f"V datasetu chybí sloupce potřebné pro model: {missing_columns}")

    X = df[input_columns].copy()

    probability_return = pipeline.predict_proba(X)[:, 1]

    df["pravdepodobnost_navratu"] = probability_return
    df["churn_risk"] = 1 - df["pravdepodobnost_navratu"]

    df["churn_segment"] = pd.cut(
        df["churn_risk"],
        bins=[-0.01, 0.33, 0.66, 1.0],
        labels=["nízké riziko", "střední riziko", "vysoké riziko"]
    )

    priority_columns = [
        "id_zakaznika",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "pocet_rezervaci_180d",
        "pocet_rezervaci_365d",
        "je_v_klubu",
        "segment",
        "oblibena_restaurace",
        "celkova_utrata",
        "pocet_emailu",
        "pocet_email_reakci",
        "pocet_bounce",
        "vratil_se",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]
    remaining_columns = [col for col in df.columns if col not in priority_columns]

    df = df[priority_columns + remaining_columns]

    df = df.sort_values(
        by=["churn_risk", "dny_od_posledni_rezervace"],
        ascending=[False, False]
    ).reset_index(drop=True)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    df.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet zákazníků: {len(df)}")

    print()
    print("Rozdělení churn segmentů:")
    print(df["churn_segment"].value_counts(dropna=False))

    print()
    print("Top 20 nejrizikovějších zákazníků:")
    print(
        df[
            [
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
        ].head(20)
    )


if __name__ == "__main__":
    main()
