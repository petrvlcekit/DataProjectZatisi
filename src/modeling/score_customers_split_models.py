from pathlib import Path
import pandas as pd
import joblib


# LEGACY / REFERENCE SCRIPT
# Scores the old CSV-based dataset with separate club/non-club demo models.
# Not called by the current DuckDB refresh pipeline.
# Current runtime scoring lives in score_customers_from_features.py.

PROJECT_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
MODELS_DIR = PROJECT_DIR / "models"

INPUT_FILE = "customer_model_dataset.csv"

CLUB_MODEL_FILE = "churn_model_club_random_forest.joblib"
NONCLUB_MODEL_FILE = "churn_model_nonclub_random_forest.joblib"

OUTPUT_FILE = "customer_churn_scores_split.csv"


def load_dataset() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / INPUT_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def load_model_bundle(filename: str) -> dict:
    path = MODELS_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Model neexistuje: {path}")

    return joblib.load(path)


def create_churn_segment(churn_risk: pd.Series) -> pd.Series:
    return pd.cut(
        churn_risk,
        bins=[-0.01, 0.33, 0.66, 1.0],
        labels=["nízké riziko", "střední riziko", "vysoké riziko"]
    )


def score_group(
    df: pd.DataFrame,
    model_bundle: dict,
    model_name: str
) -> pd.DataFrame:
    df = df.copy()

    pipeline = model_bundle["pipeline"]
    input_columns = model_bundle["input_columns"]

    missing_columns = [col for col in input_columns if col not in df.columns]

    if missing_columns:
        raise ValueError(
            f"Pro model '{model_name}' chybí v datasetu tyto sloupce: {missing_columns}"
        )

    X = df[input_columns].copy()

    probability_return = pipeline.predict_proba(X)[:, 1]

    df["model_pouzity"] = model_name
    df["pravdepodobnost_navratu"] = probability_return
    df["churn_risk"] = 1 - df["pravdepodobnost_navratu"]
    df["churn_segment"] = create_churn_segment(df["churn_risk"])

    return df


def reorder_columns(df: pd.DataFrame) -> pd.DataFrame:
    priority_columns = [
        "id_zakaznika",
        "model_pouzity",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",

        "je_v_klubu",
        "segment",
        "oblibena_restaurace",
        "oblibeny_casovy_usek",

        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "pocet_rezervaci_30d",
        "pocet_rezervaci_90d",
        "pocet_rezervaci_180d",
        "pocet_rezervaci_365d",

        "prumerna_hodina_rezervace",
        "std_hodina_rezervace",
        "pocet_casovych_useku",
        "podil_oblibeneho_casoveho_useku",
        "podil_obed",
        "podil_vecere",
        "podil_odpoledne",

        "celkova_utrata",
        "pocet_uctu",
        "prumerna_utrata_na_ucet",
        "prumerna_utrata_na_osobu",
        "pocet_objednanych_polozek",
        "nejcastejsi_kategorie_polozky",

        "pocet_emailu",
        "pocet_kampani",
        "pocet_email_reakci",
        "pocet_typu_reakci",
        "pocet_bounce",

        "vratil_se",
        "pocet_budoucich_rezervaci",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]
    remaining_columns = [col for col in df.columns if col not in priority_columns]

    return df[priority_columns + remaining_columns]


def main() -> None:
    print("Načítám customer dataset...")
    df = load_dataset()

    print(f"Počet zákazníků celkem: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")

    if "je_v_klubu" not in df.columns:
        raise ValueError("V datasetu chybí sloupec 'je_v_klubu'.")

    print()
    print("Distribuce zákazníků podle klubu:")
    print(df["je_v_klubu"].value_counts(dropna=False))

    print()
    print("Načítám modely...")
    club_bundle = load_model_bundle(CLUB_MODEL_FILE)
    nonclub_bundle = load_model_bundle(NONCLUB_MODEL_FILE)

    print(f"Club model: {MODELS_DIR / CLUB_MODEL_FILE}")
    print(f"Nonclub model: {MODELS_DIR / NONCLUB_MODEL_FILE}")

    club_df = df[df["je_v_klubu"] == "ano"].copy()
    nonclub_df = df[df["je_v_klubu"] == "ne"].copy()
    unknown_df = df[~df["je_v_klubu"].isin(["ano", "ne"])].copy()

    print()
    print(f"Počet klubových zákazníků ke scoringu: {len(club_df)}")
    print(f"Počet neklubových zákazníků ke scoringu: {len(nonclub_df)}")
    print(f"Počet zákazníků s neznámým klubem: {len(unknown_df)}")

    scored_parts = []

    if not club_df.empty:
        print()
        print("Scoruji klubové zákazníky...")
        scored_club = score_group(
            df=club_df,
            model_bundle=club_bundle,
            model_name="club"
        )
        scored_parts.append(scored_club)

    if not nonclub_df.empty:
        print()
        print("Scoruji neklubové zákazníky...")
        scored_nonclub = score_group(
            df=nonclub_df,
            model_bundle=nonclub_bundle,
            model_name="nonclub"
        )
        scored_parts.append(scored_nonclub)

    if not unknown_df.empty:
        print()
        print("⚠️ Někteří zákazníci nemají je_v_klubu = ano/ne.")
        print("Tito zákazníci nebudou scoreováni.")
        print(unknown_df["je_v_klubu"].value_counts(dropna=False))

    if not scored_parts:
        raise ValueError("Nevznikl žádný scoring výstup.")

    scores = pd.concat(scored_parts, ignore_index=True)

    scores["churn_segment"] = scores["churn_segment"].astype("string")

    scores = scores.sort_values(
        by=["churn_risk", "dny_od_posledni_rezervace", "id_zakaznika"],
        ascending=[False, False, True]
    ).reset_index(drop=True)

    scores = reorder_columns(scores)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    scores.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Výstup uložen do: {output_path}")
    print(f"Počet scoreovaných zákazníků: {len(scores)}")

    print()
    print("Kontrola pravděpodobností:")
    print(scores[["pravdepodobnost_navratu", "churn_risk"]].describe())

    print()
    print("Distribuce podle použitého modelu:")
    print(scores["model_pouzity"].value_counts(dropna=False))

    print()
    print("Distribuce churn segmentů celkem:")
    print(scores["churn_segment"].value_counts(dropna=False))

    print()
    print("Distribuce churn segmentů podle modelu:")
    print(pd.crosstab(scores["model_pouzity"], scores["churn_segment"]))

    print()
    print("Top 20 nejrizikovějších zákazníků:")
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
        "nejcastejsi_kategorie_polozky",
    ]

    columns_to_show = [col for col in columns_to_show if col in scores.columns]

    print(
        scores[columns_to_show]
        .head(20)
        .to_string(index=False)
    )

    print()
    print("Top 20 nejméně rizikových zákazníků:")
    print(
        scores[columns_to_show]
        .tail(20)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
