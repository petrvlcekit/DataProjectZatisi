from pathlib import Path
import pandas as pd
import numpy as np


# LEGACY / REFERENCE SCRIPT
# Generated the original CSV export for the demo Streamlit app.
# The current app reads mart_customer_marketing from DuckDB instead.
# Current runtime scoring lives in score_customers_from_features.py.

PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

INPUT_FILE = "customer_churn_scores_split.csv"
OUTPUT_FILE = "customer_app_export.csv"


def load_scores() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / INPUT_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def get_value(row, column: str, default=0):
    if column not in row.index:
        return default

    value = row[column]

    if pd.isna(value):
        return default

    return value


def get_campaign_segment(row) -> str:
    """
    Hlavní kampanový segment.
    Ten říká hlavní typ kampaně.
    """

    je_v_klubu = get_value(row, "je_v_klubu", "")
    pocet_rezervaci = get_value(row, "pocet_rezervaci", 0)
    oblibeny_casovy_usek = get_value(row, "oblibeny_casovy_usek", "")

    podil_brunch = get_value(row, "podil_obj_brunch", 0)
    podil_lunch = get_value(row, "podil_obj_lunch_obed", 0)
    podil_degustace = get_value(row, "podil_obj_degustacni_menu", 0)
    podil_festival = get_value(row, "podil_obj_festival_menu", 0)
    podil_vinne_parovani = get_value(row, "podil_obj_vinne_parovani", 0)

    podil_vino = (
        get_value(row, "podil_obj_vino_bile", 0)
        + get_value(row, "podil_obj_vino_cervene", 0)
        + get_value(row, "podil_obj_vino_sumive", 0)
        + get_value(row, "podil_obj_vino_rose_oranzove", 0)
        + get_value(row, "podil_obj_vino_ostatni", 0)
    )

    podil_kava = get_value(row, "podil_obj_kava", 0)
    podil_dezert = get_value(row, "podil_obj_dezert", 0)

    podil_maso = get_value(row, "podil_obj_hlavni_maso", 0)
    podil_ryba = get_value(row, "podil_obj_hlavni_ryba_morske_plody", 0)
    podil_veget = get_value(row, "podil_obj_hlavni_veget_priloha", 0)

    podil_koktejl = get_value(row, "podil_obj_koktejl", 0)
    podil_destilat = get_value(row, "podil_obj_destilat_liker", 0)

    # Klubové zákazníky segmentujeme primárně podle objednávek
    if je_v_klubu == "ano":
        if podil_brunch >= 0.25:
            return "brunch"

        if podil_lunch >= 0.25:
            return "lunch"

        if podil_degustace >= 0.15:
            return "degustace"

        if podil_festival >= 0.15:
            return "festival_menu"

        if podil_vinne_parovani >= 0.10:
            return "vinne_parovani"

        if podil_vino >= 0.20:
            return "vino"

        if podil_kava >= 0.20 or (podil_kava + podil_dezert) >= 0.30:
            return "kava_dezert"

        if podil_maso >= 0.20:
            return "maso"

        if podil_ryba >= 0.20:
            return "ryby_morske_plody"

        if podil_veget >= 0.20:
            return "vegetarianska_nabidka"

        if podil_koktejl >= 0.10 or podil_destilat >= 0.10:
            return "bar_drinky"

    # Neklubový jednorázový zákazník zůstává jako hlavní segment,
    # ale detailně ho rozlišíme přes podsegment_kampane.
    if je_v_klubu == "ne" and pocet_rezervaci <= 1:
        return "neklubovy_jednorazovy"

    # Pro zákazníky bez objednávkového signálu použijeme čas návštěvy
    if oblibeny_casovy_usek == "obed":
        return "obed"

    if oblibeny_casovy_usek == "vecere":
        return "vecere"

    if oblibeny_casovy_usek == "odpoledne":
        return "odpoledni_navsteva"

    return "obecna_reaktivace"


def get_campaign_subsegment(row, campaign_segment: str) -> str:
    """
    Jemnější podsegment pro filtrování v aplikaci.
    Hlavně rozděluje velkou skupinu neklubových jednorázových zákazníků.
    """

    je_v_klubu = get_value(row, "je_v_klubu", "")
    oblibeny_casovy_usek = get_value(row, "oblibeny_casovy_usek", "")
    oblibena_restaurace = get_value(row, "oblibena_restaurace", "")
    pocet_rezervaci = get_value(row, "pocet_rezervaci", 0)
    dny_od_posledni = get_value(row, "dny_od_posledni_rezervace", np.nan)

    if campaign_segment == "neklubovy_jednorazovy":
        if oblibeny_casovy_usek == "vecere":
            return "jednorázový večerní zákazník"

        if oblibeny_casovy_usek == "obed":
            return "jednorázový obědový zákazník"

        if oblibeny_casovy_usek == "odpoledne":
            return "jednorázový odpolední zákazník"

        return "jednorázový zákazník bez jasného času"

    if je_v_klubu == "ne" and pocet_rezervaci >= 2:
        if oblibeny_casovy_usek == "vecere":
            return "opakovaný neklubový večerní zákazník"

        if oblibeny_casovy_usek == "obed":
            return "opakovaný neklubový obědový zákazník"

        if oblibeny_casovy_usek == "odpoledne":
            return "opakovaný neklubový odpolední zákazník"

        return "opakovaný neklubový zákazník"

    if je_v_klubu == "ano":
        if pd.notna(dny_od_posledni) and dny_od_posledni <= 60:
            return "aktivní klubový zákazník"

        if pd.notna(dny_od_posledni) and dny_od_posledni <= 180:
            return "klubový zákazník k udržení"

        return "klubový zákazník k reaktivaci"

    if oblibena_restaurace not in ["", 0]:
        return f"zákazník restaurace {oblibena_restaurace}"

    return "obecný zákazník"


def get_campaign_topic(segment: str) -> str:
    mapping = {
        "brunch": "Brunch nabídka",
        "lunch": "Obědové menu",
        "degustace": "Degustační menu",
        "festival_menu": "Sezonní / festivalové menu",
        "vinne_parovani": "Vinné párování",
        "vino": "Vinná nabídka",
        "kava_dezert": "Káva a dezert",
        "maso": "Masové speciality",
        "ryby_morske_plody": "Ryby a mořské plody",
        "vegetarianska_nabidka": "Vegetariánská nabídka",
        "bar_drinky": "Bar a drinky",
        "neklubovy_jednorazovy": "Připomenutí restaurace",
        "obed": "Obědová návštěva",
        "vecere": "Večerní návštěva",
        "odpoledni_navsteva": "Odpolední návštěva",
        "obecna_reaktivace": "Obecná reaktivační kampaň",
    }

    return mapping.get(segment, "Obecná reaktivační kampaň")


def get_personalization_reason(row, segment: str, subsegment: str) -> str:
    oblibena_restaurace = get_value(row, "oblibena_restaurace", "restaurace")
    oblibeny_casovy_usek = get_value(row, "oblibeny_casovy_usek", "")
    nejcastejsi_kategorie = get_value(row, "nejcastejsi_kategorie_polozky", "")
    pocet_rezervaci = get_value(row, "pocet_rezervaci", 0)
    dny_od_posledni = get_value(row, "dny_od_posledni_rezervace", np.nan)

    if segment == "brunch":
        return "Zákazník často objednává brunchové položky."

    if segment == "lunch":
        return "Zákazník často využívá obědové menu."

    if segment == "degustace":
        return "Zákazník má vysoký podíl degustačních menu."

    if segment == "festival_menu":
        return "Zákazník reaguje na sezonní nebo festivalová menu."

    if segment == "vinne_parovani":
        return "Zákazník objednává vinné párování."

    if segment == "vino":
        return "Zákazník má vyšší podíl objednávek vína."

    if segment == "kava_dezert":
        return "Zákazník často objednává kávu nebo dezerty."

    if segment == "maso":
        return "Zákazník často objednává masová hlavní jídla."

    if segment == "ryby_morske_plody":
        return "Zákazník často objednává ryby nebo mořské plody."

    if segment == "vegetarianska_nabidka":
        return "Zákazník má vyšší podíl vegetariánských nebo přílohových položek."

    if segment == "bar_drinky":
        return "Zákazník objednává koktejly nebo destiláty."

    if segment == "neklubovy_jednorazovy":
        if oblibeny_casovy_usek == "vecere":
            return "Zákazník měl jednu návštěvu a přišel večer."

        if oblibeny_casovy_usek == "obed":
            return "Zákazník měl jednu návštěvu a přišel v obědovém čase."

        if oblibeny_casovy_usek == "odpoledne":
            return "Zákazník měl jednu návštěvu a přišel odpoledne."

        return "Zákazník měl pouze jednu návštěvu a není v klubu."

    if segment == "obed":
        return "Zákazník nejčastěji chodí v obědovém čase."

    if segment == "vecere":
        return "Zákazník nejčastěji chodí večer."

    if segment == "odpoledni_navsteva":
        return "Zákazník nejčastěji chodí odpoledne."

    if pd.notna(dny_od_posledni):
        return f"Zákazník má {int(pocet_rezervaci)} rezervací a poslední návštěva byla před {int(dny_od_posledni)} dny."

    if nejcastejsi_kategorie not in ["", 0]:
        return f"Nejčastější objednávková kategorie zákazníka je {nejcastejsi_kategorie}."

    return f"Zákazník má historii návštěv v restauraci {oblibena_restaurace}."


def get_contact_priority(row) -> str:
    churn_segment = get_value(row, "churn_segment", "")
    je_v_klubu = get_value(row, "je_v_klubu", "")
    pocet_rezervaci = get_value(row, "pocet_rezervaci", 0)
    celkova_utrata = get_value(row, "celkova_utrata", 0)
    dny_od_posledni = get_value(row, "dny_od_posledni_rezervace", np.nan)

    if churn_segment == "vysoké riziko" and je_v_klubu == "ano" and celkova_utrata > 30000:
        return "velmi vysoká"

    if churn_segment == "vysoké riziko" and je_v_klubu == "ano":
        return "vysoká"

    if churn_segment == "vysoké riziko" and pocet_rezervaci >= 2:
        return "vysoká"

    if churn_segment == "vysoké riziko" and pd.notna(dny_od_posledni) and dny_od_posledni <= 365:
        return "střední"

    if churn_segment == "vysoké riziko":
        return "nižší"

    if churn_segment == "střední riziko":
        return "nižší"

    return "nízká"


def get_recommended_action(row, campaign_segment: str, campaign_subsegment: str) -> str:
    churn_segment = get_value(row, "churn_segment", "")
    je_v_klubu = get_value(row, "je_v_klubu", "")
    tema = get_campaign_topic(campaign_segment)

    if churn_segment == "vysoké riziko" and je_v_klubu == "ano":
        return f"Poslat retenční personalizovanou kampaň: {tema}."

    if churn_segment == "vysoké riziko" and je_v_klubu == "ne":
        if campaign_subsegment == "jednorázový večerní zákazník":
            return "Poslat reaktivační večerní pozvánku."

        if campaign_subsegment == "jednorázový obědový zákazník":
            return "Poslat reaktivační pozvánku na obědové menu."

        if campaign_subsegment == "jednorázový odpolední zákazník":
            return "Poslat reaktivační pozvánku na odpolední návštěvu."

        return f"Poslat reaktivační pozvánku: {tema}."

    if churn_segment == "střední riziko":
        return f"Poslat personalizovaný newsletter: {tema}."

    if churn_segment == "nízké riziko":
        return "Neposílat slevovou retenci, stačí běžná udržovací komunikace."

    return f"Poslat obecnou personalizovanou komunikaci: {tema}."


def get_email_angle(row, campaign_segment: str, campaign_subsegment: str) -> str:
    oblibena_restaurace = get_value(row, "oblibena_restaurace", "naše restaurace")

    if campaign_subsegment == "jednorázový večerní zákazník":
        return f"Připomenutí večerní návštěvy v restauraci {oblibena_restaurace}"

    if campaign_subsegment == "jednorázový obědový zákazník":
        return f"Pozvánka na obědové menu v restauraci {oblibena_restaurace}"

    if campaign_subsegment == "jednorázový odpolední zákazník":
        return f"Pozvánka na odpolední návštěvu v restauraci {oblibena_restaurace}"

    if campaign_segment == "brunch":
        return f"Pozvánka na brunch v restauraci {oblibena_restaurace}"

    if campaign_segment == "lunch" or campaign_segment == "obed":
        return f"Nové obědové menu v restauraci {oblibena_restaurace}"

    if campaign_segment == "degustace":
        return f"Degustační menu v restauraci {oblibena_restaurace}"

    if campaign_segment == "festival_menu":
        return f"Sezonní menu v restauraci {oblibena_restaurace}"

    if campaign_segment == "vinne_parovani" or campaign_segment == "vino":
        return f"Vinné párování a výběr vín v restauraci {oblibena_restaurace}"

    if campaign_segment == "kava_dezert":
        return f"Káva a dezert v restauraci {oblibena_restaurace}"

    if campaign_segment == "maso":
        return f"Masové speciality v restauraci {oblibena_restaurace}"

    if campaign_segment == "ryby_morske_plody":
        return f"Ryby a mořské plody v restauraci {oblibena_restaurace}"

    if campaign_segment == "vegetarianska_nabidka":
        return f"Vegetariánská nabídka v restauraci {oblibena_restaurace}"

    if campaign_segment == "bar_drinky":
        return f"Večerní drinky v restauraci {oblibena_restaurace}"

    if campaign_segment == "vecere":
        return f"Pozvánka na večerní návštěvu v restauraci {oblibena_restaurace}"

    if campaign_segment == "neklubovy_jednorazovy":
        return f"Připomenutí návštěvy restaurace {oblibena_restaurace}"

    return f"Personalizovaná pozvánka do restaurace {oblibena_restaurace}"


def create_app_export(scores: pd.DataFrame) -> pd.DataFrame:
    df = scores.copy()

    df["kampanovy_segment"] = df.apply(get_campaign_segment, axis=1)

    df["podsegment_kampane"] = df.apply(
        lambda row: get_campaign_subsegment(row, row["kampanovy_segment"]),
        axis=1
    )

    df["tema_kampane"] = df["kampanovy_segment"].apply(get_campaign_topic)

    df["personalizacni_duvod"] = df.apply(
        lambda row: get_personalization_reason(
            row,
            row["kampanovy_segment"],
            row["podsegment_kampane"]
        ),
        axis=1
    )

    df["priorita_kontaktu"] = df.apply(get_contact_priority, axis=1)

    df["doporučena_akce"] = df.apply(
        lambda row: get_recommended_action(
            row,
            row["kampanovy_segment"],
            row["podsegment_kampane"]
        ),
        axis=1
    )

    df["emailovy_uhel"] = df.apply(
        lambda row: get_email_angle(
            row,
            row["kampanovy_segment"],
            row["podsegment_kampane"]
        ),
        axis=1
    )

    priority_columns = [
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

        "celkova_utrata",
        "pocet_uctu",
        "prumerna_utrata_na_ucet",
        "prumerna_utrata_na_osobu",
        "pocet_objednanych_polozek",
        "nejcastejsi_kategorie_polozky",

        "podil_obj_brunch",
        "podil_obj_lunch_obed",
        "podil_obj_degustacni_menu",
        "podil_obj_festival_menu",
        "podil_obj_vinne_parovani",
        "podil_obj_vino_bile",
        "podil_obj_vino_cervene",
        "podil_obj_vino_sumive",
        "podil_obj_kava",
        "podil_obj_dezert",

        "pocet_emailu",
        "pocet_kampani",
        "pocet_email_reakci",
        "pocet_typu_reakci",
        "pocet_bounce",

        "vratil_se",
        "pocet_budoucich_rezervaci",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]

    return df[priority_columns]


def main() -> None:
    input_path = PROCESSED_DIR / INPUT_FILE

    if not input_path.exists():
        raise FileNotFoundError(f"Soubor neexistuje: {input_path}")

    print("Načítám split churn scores...")
    scores = load_scores()

    print(f"Počet zákazníků: {len(scores)}")
    print(f"Počet sloupců: {scores.shape[1]}")

    required_columns = [
        "id_zakaznika",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "je_v_klubu",
        "model_pouzity",
    ]

    missing_columns = [col for col in required_columns if col not in scores.columns]

    if missing_columns:
        raise ValueError(f"Chybí povinné sloupce: {missing_columns}")

    print()
    print("Vytvářím export pro aplikaci...")
    app_export = create_app_export(scores)

    priority_order = {
        "velmi vysoká": 1,
        "vysoká": 2,
        "střední": 3,
        "nižší": 4,
        "nízká": 5,
    }

    app_export["priorita_sort"] = app_export["priorita_kontaktu"].map(priority_order).fillna(99)

    app_export = app_export.sort_values(
        by=["priorita_sort", "churn_risk", "id_zakaznika"],
        ascending=[True, False, True]
    ).reset_index(drop=True)

    app_export = app_export.drop(columns=["priorita_sort"])

    output_path = PROCESSED_DIR / OUTPUT_FILE

    app_export.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Export uložen do: {output_path}")
    print(f"Počet zákazníků v exportu: {len(app_export)}")
    print(f"Počet sloupců v exportu: {app_export.shape[1]}")

    print()
    print("Distribuce churn segmentů:")
    print(app_export["churn_segment"].value_counts(dropna=False))

    print()
    print("Distribuce kampanových segmentů:")
    print(app_export["kampanovy_segment"].value_counts(dropna=False))

    print()
    print("Distribuce podsegmentů kampaně:")
    print(app_export["podsegment_kampane"].value_counts(dropna=False).head(30))

    print()
    print("Distribuce témat kampaní:")
    print(app_export["tema_kampane"].value_counts(dropna=False))

    print()
    print("Distribuce priorit kontaktu:")
    print(app_export["priorita_kontaktu"].value_counts(dropna=False))

    print()
    print("Kampanové segmenty podle churn segmentu:")
    print(pd.crosstab(app_export["churn_segment"], app_export["kampanovy_segment"]))

    print()
    print("Podsegmenty podle churn segmentu:")
    print(pd.crosstab(app_export["churn_segment"], app_export["podsegment_kampane"]))

    print()
    print("Top 20 zákazníků pro kontakt:")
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

    columns_to_show = [col for col in columns_to_show if col in app_export.columns]

    print(
        app_export[columns_to_show]
        .head(20)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
