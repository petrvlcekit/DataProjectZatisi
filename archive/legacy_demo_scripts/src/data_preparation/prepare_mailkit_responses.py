from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


RAW_FILE_1 = "mailkit_responses.csv"
RAW_FILE_2 = "mailkit_responses_2.csv"

MAILKIT_FILE = "mailkit_unified.csv"
OUTPUT_FILE = "mailkit_responses_unified.csv"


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


def normalize_response_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Sjednotí názvy sloupců v response datech."""
    df = df.copy()

    df.columns = df.columns.str.strip()

    df = df.rename(columns={
        "id_customer": "id_zakaznika",
        "ID_customer": "id_zakaznika",
    })

    if "id_zakaznika" not in df.columns:
        df["id_zakaznika"] = pd.NA

    return df


def prepare_mailkit_lookup() -> pd.DataFrame:
    """
    Připraví lookup tabulku z mailkit_unified.csv.

    Primárně dohledáváme id_zakaznika přes ID_send.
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
    responses: pd.DataFrame,
    mailkit_lookup: pd.DataFrame
) -> pd.DataFrame:
    """Doplní chybějící id_zakaznika v responses přes ID_send z Mailkitu."""
    responses = responses.copy()

    responses["ID_send"] = responses["ID_send"].astype("string").str.strip()
    responses["id_zakaznika"] = responses["id_zakaznika"].astype("string").str.strip()

    responses = responses.merge(
        mailkit_lookup.rename(columns={"id_zakaznika": "id_zakaznika_mailkit"}),
        on="ID_send",
        how="left"
    )

    responses["id_zakaznika"] = responses["id_zakaznika"].fillna(
        responses["id_zakaznika_mailkit"]
    )

    responses = responses.drop(columns=["id_zakaznika_mailkit"])

    return responses


def clean_mail_responses(df: pd.DataFrame) -> pd.DataFrame:
    """Základní očištění sjednocených response dat."""
    df = df.copy()

    df = df.replace("", pd.NA)

    df["id_zakaznika"] = pd.to_numeric(
        df["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    if "date" in df.columns:
        df["date"] = pd.to_datetime(
            df["date"],
            format="%d.%m.%Y %H:%M",
            errors="coerce"
        )

    numeric_columns = [
        "ID_user_list",
        "unsubscribe_answer",
        "ID_send",
        "ID_message",
        "ID_url",
        "ID_send_message",
        "ID_log",
        "ID_email",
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
        "date",
        "id_zakaznika",
        "type",
        "link_type",
        "campaign_name",
        "subject",
        "ID_email",
        "ID_send",
        "ID_message",
        "ID_send_message",
        "link_text",
        "link_url",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]
    remaining_columns = [col for col in df.columns if col not in priority_columns]

    df = df[priority_columns + remaining_columns]

    sort_columns = [
        col for col in ["date", "id_zakaznika", "ID_send"]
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

    responses_1 = load_raw_csv(RAW_FILE_1)
    responses_2 = load_raw_csv(RAW_FILE_2)

    responses_1 = normalize_response_columns(responses_1)
    responses_2 = normalize_response_columns(responses_2)

    print()
    print("Počet řádků před spojením:")
    print(f"{RAW_FILE_1}: {len(responses_1)}")
    print(f"{RAW_FILE_2}: {len(responses_2)}")

    mailkit_lookup = prepare_mailkit_lookup()

    missing_before = (
        responses_1["id_zakaznika"].isna().sum()
        + responses_2["id_zakaznika"].isna().sum()
    )

    responses_all = pd.concat(
        [responses_1, responses_2],
        ignore_index=True
    )

    responses_all = fill_customer_id_from_mailkit(
        responses=responses_all,
        mailkit_lookup=mailkit_lookup
    )

    missing_after_lookup = responses_all["id_zakaznika"].isna().sum()

    # Odstraníme řádky, kde se nepodařilo dohledat id_zakaznika
    responses_all = responses_all.dropna(subset=["id_zakaznika"]).reset_index(drop=True)

    removed_without_customer_id = missing_after_lookup

    responses_all = clean_mail_responses(responses_all)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    responses_all.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet řádků: {len(responses_all)}")

    print()
    print("Doplnění id_zakaznika:")
    print(f"Chybějící před lookupem: {missing_before}")
    print(f"Odstraněno bez ID:       {removed_without_customer_id}")

    print()
    print("Sloupce:")
    print(list(responses_all.columns))

    print()
    print("Počet chybějících hodnot:")
    print(responses_all.isna().sum())

    print()
    print("Počet reakcí podle typu:")
    if "type" in responses_all.columns:
        print(responses_all["type"].value_counts(dropna=False))

    print()
    print("Náhled dat:")
    print(responses_all.head(10))


if __name__ == "__main__":
    main()