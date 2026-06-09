from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def load_csv(filename: str) -> pd.DataFrame:
    """
    Načte CSV soubor ze složky data/raw.

    Objednávkové soubory jsou podle ukázky oddělené tabulátorem.
    """
    return pd.read_csv(
        RAW_DIR / filename,
        sep=";",
        encoding="utf-8-sig"
    )


def prepare_orders_1() -> pd.DataFrame:
    """
    Připraví soubor objednavky.csv.

    Původní sloupce:
    CustomerKey, City, RecordNumber, SourceKey, RecipeDescription, Date,
    PriceCategoryKey, Name, AmountWithVAT, DinnerLunchKey, Language,
    NumberOfCovers, ID_customer
    """
    df = load_csv("objednavky.csv")

    result = pd.DataFrame({
        "datum": df["Date"],
        "id_zakaznika": df["ID_customer"],
        "ucet": df["RecordNumber"],
        "mesto": df["City"],
        "source_key": df["SourceKey"],
        "polozka": df["RecipeDescription"],
        "cenova_kategorie": df["PriceCategoryKey"],
        "segment": df["Name"],
        "utrata": df["AmountWithVAT"],
        "obed_vecere": df["DinnerLunchKey"],
        "jazyk": df["Language"],
        "NumberOfCovers": df["NumberOfCovers"]
    })

    return result


def prepare_orders_2() -> pd.DataFrame:
    """
    Připraví soubor objednavky_2.csv.

    Původní sloupce:
    CustomerKey, City, RecordNumber, CenterKey, RecipeDescription, Date,
    PriceCategoryKey, Segment, AmountWithVAT, DinnerLunchKey, Language,
    NumberOfCovers, ID_customer

    Poznámka:
    Ve druhé tabulce není SourceKey, ale CenterKey.
    Proto ho sjednotíme pod společný název source_key.
    """
    df = load_csv("objednavky_2.csv")

    result = pd.DataFrame({
        "datum": df["Date"],
        "id_zakaznika": df["ID_customer"],
        "ucet": df["RecordNumber"],
        "mesto": df["City"],
        "source_key": df["CenterKey"],
        "polozka": df["RecipeDescription"],
        "cenova_kategorie": df["PriceCategoryKey"],
        "segment": df["Segment"],
        "utrata": df["AmountWithVAT"],
        "obed_vecere": df["DinnerLunchKey"],
        "jazyk": df["Language"],
        "NumberOfCovers": df["NumberOfCovers"]
    })

    return result


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Základní sjednocení datových typů a očištění hodnot."""
    df = df.copy()

    # Prázdné hodnoty sjednotíme
    df = df.replace("", pd.NA)

    # Datum převedeme na datetime
    df["datum"] = pd.to_datetime(
        df["datum"],
        format="%d.%m.%Y",
        errors="coerce"
    ).dt.date

    # Číselné sloupce
    numeric_columns = [
        "id_zakaznika",
        "ucet",
        "source_key",
        "cenova_kategorie",
        "obed_vecere",
        "NumberOfCovers"
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        ).astype("Int64")

    # Utrata má v některých souborech desetinnou čárku, proto ji převedeme na číslo
    df["utrata"] = (
        df["utrata"]
        .astype("string")
        .str.replace(",", ".", regex=False)
    )

    df["utrata"] = pd.to_numeric(
        df["utrata"],
        errors="coerce"
    )

    # Textové sloupce očistíme od přebytečných mezer
    text_columns = [
        "mesto",
        "polozka",
        "segment",
        "jazyk"
    ]

    for col in text_columns:
        df[col] = df[col].astype("string").str.strip()

    # Sjednocení hodnot ve sloupci segment / klub stejně jako u rezervací
    df["segment"] = df["segment"].replace({
        "Ano": "ano",
        "Yes": "ano",
        "Self-checked Member": "ano"
    })

    # Seřazení sloupců
    df = df[
        [
            "datum",
            "id_zakaznika",
            "ucet",
            "mesto",
            "source_key",
            "polozka",
            "cenova_kategorie",
            "segment",
            "utrata",
            "obed_vecere",
            "jazyk",
            "NumberOfCovers"
        ]
    ]

    # Seřazení podle data a účtu
    df = df.sort_values(
        by=["datum", "ucet", "id_zakaznika"],
        ascending=True
    ).reset_index(drop=True)

    return df


def main() -> None:
    print("PROJECT_DIR:", PROJECT_DIR)
    print("RAW_DIR:", RAW_DIR)
    print("PROCESSED_DIR:", PROCESSED_DIR)

    orders_1 = prepare_orders_1()
    orders_2 = prepare_orders_2()

    orders_all = pd.concat(
        [
            orders_1,
            orders_2
        ],
        ignore_index=True
    )

    orders_all = clean_orders(orders_all)

    output_path = PROCESSED_DIR / "orders_unified.csv"

    orders_all.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet řádků: {len(orders_all)}")
    print()
    print("Náhled dat:")
    print(orders_all.head(10))
    print()
    print("Počet chybějících hodnot:")
    print(orders_all.isna().sum())


if __name__ == "__main__":
    main()