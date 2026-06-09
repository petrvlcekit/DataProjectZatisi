from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


RAW_FILE_1 = "campaign_details.csv"
RAW_FILE_2 = "campaign_details_2.csv"

OUTPUT_FILE = "campaign_details_unified.csv"


def load_csv(filename: str) -> pd.DataFrame:
    """Načte raw CSV soubor jako text."""
    return pd.read_csv(
        RAW_DIR / filename,
        sep=";",
        encoding="utf-8-sig",
        dtype="string"
    )


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Očistí názvy sloupců."""
    df = df.copy()
    df.columns = df.columns.str.strip()
    return df


def clean_campaign_details(df: pd.DataFrame) -> pd.DataFrame:
    """Základní očištění campaign details dat."""
    df = df.copy()

    df = df.replace("", pd.NA)

    # Datumové sloupce
    if "DATE" in df.columns:
        df["DATE"] = pd.to_datetime(
            df["DATE"],
            format="%d.%m.%Y %H:%M",
            errors="coerce"
        )

    if "DATE2" in df.columns:
        df["DATE2"] = pd.to_datetime(
            df["DATE2"],
            format="%d.%m.%Y",
            errors="coerce"
        ).dt.date

    # Sloupce s celými čísly
    integer_columns = [
        "DELIVERED_COUNT",
        "PRINT_COUNT",
        "CONVERSION_COUNT_U",
        "CONVERSION_COUNT",
        "UNSUBSCRIBE",
        "READ_COUNT",
        "CLICK_COUNT_U",
        "SEND_COUNT",
        "REV",
        "SPAM_REPORT",
        "CLICK_COUNT",
        "ID_SEND",
        "FORWARD_COUNT",
        "READ_COUNT_U",
    ]

    for col in integer_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            ).astype("Int64")

    # Sloupce s desetinnými čísly
    float_columns = [
        "CLICK_RATE",
        "CLICK_RATE2",
    ]

    for col in float_columns:
        if col in df.columns:
            df[col] = (
                df[col]
                .astype("string")
                .str.replace(",", ".", regex=False)
            )

            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            )

    # Textové sloupce očistíme od mezer
    text_columns = df.select_dtypes(include=["object", "string"]).columns

    for col in text_columns:
        df[col] = df[col].astype("string").str.strip()

    # Hlavní sloupce dáme na začátek
    priority_columns = [
        "DATE",
        "DATE2",
        "ID_SEND",
        "CAMPAIGN_NAME",
        "SUBJECT",
        "FROM",
        "SEND_COUNT",
        "DELIVERED_COUNT",
        "READ_COUNT",
        "READ_COUNT_U",
        "CLICK_COUNT",
        "CLICK_COUNT_U",
        "CLICK_RATE",
        "CLICK_RATE2",
        "UNSUBSCRIBE",
        "SPAM_REPORT",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]
    remaining_columns = [col for col in df.columns if col not in priority_columns]

    df = df[priority_columns + remaining_columns]

    # Seřazení podle data a ID kampaně
    sort_columns = [
        col for col in ["DATE", "ID_SEND"]
        if col in df.columns
    ]

    df = df.sort_values(
        by=sort_columns,
        ascending=True
    ).reset_index(drop=True)

    return df


def main() -> None:
    print("PROJECT_DIR:", PROJECT_DIR)
    print("RAW_DIR:", RAW_DIR)
    print("PROCESSED_DIR:", PROCESSED_DIR)

    campaign_1 = load_csv(RAW_FILE_1)
    campaign_2 = load_csv(RAW_FILE_2)

    campaign_1 = normalize_columns(campaign_1)
    campaign_2 = normalize_columns(campaign_2)

    print()
    print("Počet řádků před spojením:")
    print(f"{RAW_FILE_1}: {len(campaign_1)}")
    print(f"{RAW_FILE_2}: {len(campaign_2)}")

    print()
    print("Sloupce v prvním souboru:")
    print(list(campaign_1.columns))

    print()
    print("Sloupce ve druhém souboru:")
    print(list(campaign_2.columns))

    campaign_all = pd.concat(
        [campaign_1, campaign_2],
        ignore_index=True,
        sort=False
    )

    campaign_all = clean_campaign_details(campaign_all)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    campaign_all.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet řádků: {len(campaign_all)}")

    print()
    print("Sloupce výstupu:")
    print(list(campaign_all.columns))

    print()
    print("Počet chybějících hodnot:")
    print(campaign_all.isna().sum())

    print()
    print("Náhled dat:")
    print(campaign_all.head(10))


if __name__ == "__main__":
    main()