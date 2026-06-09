from pathlib import Path
import pandas as pd
import numpy as np


PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

APP_EXPORT_FILE = "customer_app_export.csv"


def load_app_export() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / APP_EXPORT_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def print_check_result(condition: bool, success_message: str, error_message: str) -> None:
    if condition:
        print(f"✅ {success_message}")
    else:
        print(f"❌ {error_message}")


def main() -> None:
    path = PROCESSED_DIR / APP_EXPORT_FILE

    print("=" * 80)
    print("KONTROLA CUSTOMER APP EXPORT")
    print("=" * 80)

    if not path.exists():
        raise FileNotFoundError(f"Soubor neexistuje: {path}")

    df = load_app_export()

    print()
    print(f"Soubor: {path}")
    print(f"Počet řádků: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")

    required_columns = [
        "id_zakaznika",

        "model_pouzity",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "priorita_kontaktu",

        "kampanovy_segment",
        "podsegment_kampane",
        "tema_kampane",
        "emailovy_uhel",
        "doporučena_akce",
        "personalizacni_duvod",

        "je_v_klubu",
        "oblibena_restaurace",
        "oblibeny_casovy_usek",

        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
    ]

    print()
    print("Kontrola povinných sloupců:")
    missing_columns = [col for col in required_columns if col not in df.columns]

    print_check_result(
        len(missing_columns) == 0,
        "Všechny povinné sloupce existují.",
        f"Chybí sloupce: {missing_columns}"
    )

    if missing_columns:
        print()
        print("Kontrola nemůže pokračovat kompletně, protože chybí povinné sloupce.")
        return

    print()
    print("Kontrola duplicit zákazníků:")
    duplicate_count = df["id_zakaznika"].duplicated().sum()

    print_check_result(
        duplicate_count == 0,
        "Každý zákazník je v exportu právě jednou.",
        f"Počet duplicitních zákazníků: {duplicate_count}"
    )

    print()
    print("Kontrola prázdných ID zákazníků:")
    missing_customer_ids = df["id_zakaznika"].isna().sum()

    print_check_result(
        missing_customer_ids == 0,
        "Žádný zákazník nemá prázdné ID.",
        f"Počet zákazníků bez ID: {missing_customer_ids}"
    )

    print()
    print("Kontrola pravděpodobností v intervalu 0 až 1:")

    for col in ["pravdepodobnost_navratu", "churn_risk"]:
        ok = df[col].between(0, 1).all()

        print_check_result(
            ok,
            f"{col} je v intervalu 0 až 1.",
            f"{col} obsahuje hodnoty mimo interval 0 až 1."
        )

    print()
    print("Kontrola vztahu churn_risk + pravdepodobnost_navratu = 1:")

    probability_diff = (
        df["churn_risk"]
        + df["pravdepodobnost_navratu"]
        - 1
    ).abs()

    max_diff = probability_diff.max()

    print_check_result(
        max_diff < 1e-8,
        "Součet churn_risk + pravdepodobnost_navratu sedí.",
        f"Maximální odchylka je {max_diff}"
    )

    print()
    print("Kontrola povolených hodnot:")

    expected_models = {"club", "nonclub"}
    actual_models = set(df["model_pouzity"].dropna().unique())

    print_check_result(
        actual_models.issubset(expected_models),
        "model_pouzity obsahuje jen očekávané hodnoty.",
        f"Neočekávané hodnoty model_pouzity: {actual_models - expected_models}"
    )

    expected_club_values = {"ano", "ne"}
    actual_club_values = set(df["je_v_klubu"].dropna().unique())

    print_check_result(
        actual_club_values.issubset(expected_club_values),
        "je_v_klubu obsahuje jen hodnoty ano/ne.",
        f"Neočekávané hodnoty je_v_klubu: {actual_club_values - expected_club_values}"
    )

    expected_churn_segments = {
        "nízké riziko",
        "střední riziko",
        "vysoké riziko",
    }

    actual_churn_segments = set(df["churn_segment"].dropna().unique())

    print_check_result(
        actual_churn_segments.issubset(expected_churn_segments),
        "churn_segment obsahuje jen očekávané hodnoty.",
        f"Neočekávané hodnoty churn_segment: {actual_churn_segments - expected_churn_segments}"
    )

    expected_priorities = {
        "velmi vysoká",
        "vysoká",
        "střední",
        "nižší",
        "nízká",
    }

    actual_priorities = set(df["priorita_kontaktu"].dropna().unique())

    print_check_result(
        actual_priorities.issubset(expected_priorities),
        "priorita_kontaktu obsahuje jen očekávané hodnoty.",
        f"Neočekávané hodnoty priorita_kontaktu: {actual_priorities - expected_priorities}"
    )

    print()
    print("Kontrola neprázdných kampanových polí:")

    text_columns = [
        "kampanovy_segment",
        "podsegment_kampane",
        "tema_kampane",
        "emailovy_uhel",
        "doporučena_akce",
        "personalizacni_duvod",
    ]

    for col in text_columns:
        missing_count = df[col].isna().sum()
        empty_count = (df[col].astype("string").str.strip() == "").sum()
        total_problem_count = missing_count + empty_count

        print_check_result(
            total_problem_count == 0,
            f"{col} není prázdný.",
            f"{col} má prázdné hodnoty: {total_problem_count}"
        )

    print()
    print("Kontrola správného modelu podle klubu:")

    club_wrong = df[
        (df["je_v_klubu"] == "ano")
        & (df["model_pouzity"] != "club")
    ]

    nonclub_wrong = df[
        (df["je_v_klubu"] == "ne")
        & (df["model_pouzity"] != "nonclub")
    ]

    print_check_result(
        len(club_wrong) == 0,
        "Všichni kluboví zákazníci mají model_pouzity = club.",
        f"Špatně scoreovaní kluboví zákazníci: {len(club_wrong)}"
    )

    print_check_result(
        len(nonclub_wrong) == 0,
        "Všichni nekluboví zákazníci mají model_pouzity = nonclub.",
        f"Špatně scoreovaní nekluboví zákazníci: {len(nonclub_wrong)}"
    )

    print()
    print("Kontrola logiky podsegmentů:")

    nonclub_single_wrong = df[
        (df["kampanovy_segment"] == "neklubovy_jednorazovy")
        & (~df["podsegment_kampane"].isin([
            "jednorázový večerní zákazník",
            "jednorázový obědový zákazník",
            "jednorázový odpolední zákazník",
            "jednorázový zákazník bez jasného času",
        ]))
    ]

    print_check_result(
        len(nonclub_single_wrong) == 0,
        "Nekluboví jednorázoví zákazníci mají správný podsegment.",
        f"Nesprávné podsegmenty u neklubových jednorázových zákazníků: {len(nonclub_single_wrong)}"
    )

    club_subsegment_wrong = df[
        (df["je_v_klubu"] == "ano")
        & (~df["podsegment_kampane"].isin([
            "aktivní klubový zákazník",
            "klubový zákazník k udržení",
            "klubový zákazník k reaktivaci",
        ]))
    ]

    print_check_result(
        len(club_subsegment_wrong) == 0,
        "Kluboví zákazníci mají správný typ podsegmentu.",
        f"Nesprávné podsegmenty u klubových zákazníků: {len(club_subsegment_wrong)}"
    )

    print()
    print("Souhrn distribucí:")
    print()
    print("Distribuce podle modelu:")
    print(df["model_pouzity"].value_counts(dropna=False))

    print()
    print("Distribuce podle klubu:")
    print(df["je_v_klubu"].value_counts(dropna=False))

    print()
    print("Distribuce churn segmentů:")
    print(df["churn_segment"].value_counts(dropna=False))

    print()
    print("Distribuce priorit kontaktu:")
    print(df["priorita_kontaktu"].value_counts(dropna=False))

    print()
    print("Distribuce kampanových segmentů:")
    print(df["kampanovy_segment"].value_counts(dropna=False))

    print()
    print("Distribuce podsegmentů kampaně:")
    print(df["podsegment_kampane"].value_counts(dropna=False).head(30))

    print()
    print("Kampanové segmenty podle churn segmentu:")
    print(pd.crosstab(df["churn_segment"], df["kampanovy_segment"]))

    print()
    print("Podsegmenty podle churn segmentu:")
    print(pd.crosstab(df["churn_segment"], df["podsegment_kampane"]))

    print()
    print("Popis pravděpodobností:")
    print(df[["pravdepodobnost_navratu", "churn_risk"]].describe())

    print()
    print("Top 20 zákazníků podle priority a rizika:")

    priority_order = {
        "velmi vysoká": 1,
        "vysoká": 2,
        "střední": 3,
        "nižší": 4,
        "nízká": 5,
    }

    df_preview = df.copy()
    df_preview["priorita_sort"] = df_preview["priorita_kontaktu"].map(priority_order).fillna(99)

    df_preview = df_preview.sort_values(
        by=["priorita_sort", "churn_risk", "id_zakaznika"],
        ascending=[True, False, True]
    )

    columns_to_show = [
        "id_zakaznika",
        "churn_risk",
        "churn_segment",
        "priorita_kontaktu",
        "kampanovy_segment",
        "podsegment_kampane",
        "tema_kampane",
        "je_v_klubu",
        "oblibena_restaurace",
        "pocet_rezervaci",
        "dny_od_posledni_rezervace",
        "doporučena_akce",
    ]

    columns_to_show = [col for col in columns_to_show if col in df_preview.columns]

    print(
        df_preview[columns_to_show]
        .head(20)
        .to_string(index=False)
    )

    print()
    print("Hotovo.")


if __name__ == "__main__":
    main()