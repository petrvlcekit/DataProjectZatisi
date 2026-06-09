from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


RAW_FILE_1 = "mailkit_bounce_responses.csv"
RAW_FILE_2 = "mailkit_bounce_responses_2.csv"

MAILKIT_FILE = "mailkit_unified.csv"
OUTPUT_FILE = "mailkit_bounce_responses_unified.csv"


def load_raw_csv(filename: str) -> pd.DataFrame:
    """Načte raw CSV soubor jako text."""
    return pd.read_csv(
        RAW_DIR / filename,
        sep=";",
        encoding="utf-8-sig",
        dtype="string"
    )


def load_processed_csv(filename: str) -> pd.DataFrame:
    """Načte processed CSV soubor jako text."""
    return pd.read_csv(
        PROCESSED_DIR / filename,
        sep=";",
        encoding="utf-8-sig",
        dtype="string"
    )


def normalize_bounce_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Sjednotí názvy sloupců v bounce response datech."""
    df = df.copy()

    df.columns = df.columns.str.strip()

    df = df.rename(columns={
        "id_customer": "id_zakaznika",
        "ID_customer": "id_zakaznika",
        "ID_SEND_MESSGE": "ID_SEND_MESSAGE",
    })

    if "id_zakaznika" not in df.columns:
        df["id_zakaznika"] = pd.NA

    return df


def prepare_mailkit_lookup() -> pd.DataFrame:
    """
    Připraví lookup tabulku z mailkit_unified.csv.

    id_zakaznika dohledáváme přes ID_send.
    """
    mailkit = load_processed_csv(MAILKIT_FILE)
    mailkit.columns = mailkit.columns.str.strip()

    required_columns = ["ID_send", "id_zakaznika"]

    missing_columns = [col for col in required_columns if col not in mailkit.columns]

    if missing_columns:
        raise ValueError(
            f"V {MAILKIT_FILE} chybí sloupce potřebné pro lookup: {missing_columns}"
        )

    lookup = mailkit[["ID_send", "id_zakaznika"]].copy()

    lookup["ID_send"] = lookup["ID_send"].astype("string").str.strip()
    lookup["id_zakaznika"] = lookup["id_zakaznika"].astype("string").str.strip()

    lookup = lookup.dropna(subset=["ID_send", "id_zakaznika"])
    lookup = lookup.drop_duplicates(subset=["ID_send"])

    return lookup


def fill_customer_id_from_mailkit(
    bounces: pd.DataFrame,
    mailkit_lookup: pd.DataFrame
) -> pd.DataFrame:
    """Doplní chybějící id_zakaznika přes ID_SEND z Mailkitu."""
    bounces = bounces.copy()

    bounces["ID_SEND"] = bounces["ID_SEND"].astype("string").str.strip()
    bounces["id_zakaznika"] = bounces["id_zakaznika"].astype("string").str.strip()

    lookup = mailkit_lookup.rename(columns={
        "ID_send": "ID_SEND",
        "id_zakaznika": "id_zakaznika_mailkit"
    })

    bounces = bounces.merge(
        lookup,
        on="ID_SEND",
        how="left"
    )

    bounces["id_zakaznika"] = bounces["id_zakaznika"].fillna(
        bounces["id_zakaznika_mailkit"]
    )

    bounces = bounces.drop(columns=["id_zakaznika_mailkit"])

    return bounces


def clean_bounce_responses(df: pd.DataFrame) -> pd.DataFrame:
    """Základní očištění sjednocených bounce response dat."""
    df = df.copy()

    df = df.replace("", pd.NA)

    df["id_zakaznika"] = pd.to_numeric(
        df["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    numeric_columns = [
        "ID_SEND_MESSAGE",
        "ID_UNDELIVERED_LOG",
        "ID_SEND",
        "ID_EMAIL",
        "ID_USER_LIST",
        "ID_MESSAGE",
    ]

    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            ).astype("Int64")

    text_columns = df.select_dtypes(include=["object", "string"]).columns

    for col in text_columns:
        df[col] = df[col].astype("string").str.strip()

    priority_columns = [
        "id_zakaznika",
        "ID_SEND",
        "ID_SEND_MESSAGE",
        "ID_EMAIL",
        "ID_MESSAGE",
        "RECIPIENT_STATUS",
        "BOUNCE_CAT",
        "STATUS",
        "CAMPAIGN_NAME",
        "SUBJECT",
        "TEXT_STATUS",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]
    remaining_columns = [col for col in df.columns if col not in priority_columns]

    df = df[priority_columns + remaining_columns]

    sort_columns = [
        col for col in ["id_zakaznika", "ID_SEND", "ID_EMAIL"]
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

    print("\nCSV soubory v data/raw:")
    for file in RAW_DIR.glob("*.csv"):
        print("-", file.name)

    bounces_1 = load_raw_csv(RAW_FILE_1)
    bounces_2 = load_raw_csv(RAW_FILE_2)

    bounces_1 = normalize_bounce_columns(bounces_1)
    bounces_2 = normalize_bounce_columns(bounces_2)

    print()
    print("Počet řádků před spojením:")
    print(f"{RAW_FILE_1}: {len(bounces_1)}")
    print(f"{RAW_FILE_2}: {len(bounces_2)}")

    mailkit_lookup = prepare_mailkit_lookup()

    missing_before = (
        bounces_1["id_zakaznika"].isna().sum()
        + bounces_2["id_zakaznika"].isna().sum()
    )

    bounces_all = pd.concat(
        [bounces_1, bounces_2],
        ignore_index=True
    )

    bounces_all = fill_customer_id_from_mailkit(
        bounces=bounces_all,
        mailkit_lookup=mailkit_lookup
    )

    missing_after_lookup = bounces_all["id_zakaznika"].isna().sum()

    # Řádky bez id_zakaznika odstraníme, protože je neumíme propojit na zákazníka
    bounces_all = bounces_all.dropna(subset=["id_zakaznika"]).reset_index(drop=True)

    removed_without_customer_id = missing_after_lookup

    bounces_all = clean_bounce_responses(bounces_all)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    bounces_all.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet řádků: {len(bounces_all)}")

    print()
    print("Doplnění id_zakaznika:")
    print(f"Chybějící před lookupem: {missing_before}")
    print(f"Chybějící po lookupu:    {missing_after_lookup}")
    print(f"Odstraněno bez ID:       {removed_without_customer_id}")

    print()
    print("Sloupce:")
    print(list(bounces_all.columns))

    print()
    print("Počet chybějících hodnot:")
    print(bounces_all.isna().sum())

    print()
    print("Počet bounce záznamů podle RECIPIENT_STATUS:")
    if "RECIPIENT_STATUS" in bounces_all.columns:
        print(bounces_all["RECIPIENT_STATUS"].value_counts(dropna=False))

    print()
    print("Počet bounce záznamů podle BOUNCE_CAT:")
    if "BOUNCE_CAT" in bounces_all.columns:
        print(bounces_all["BOUNCE_CAT"].value_counts(dropna=False))

    print()
    print("Náhled dat:")
    print(bounces_all.head(10))


if __name__ == "__main__":
    main()