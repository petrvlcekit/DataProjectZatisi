from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def load_csv(filename: str) -> pd.DataFrame:
    """
    Načte Mailkit CSV soubor ze složky data/raw.

    Všechny sloupce načítáme jako text, protože Mailkit exporty často
    obsahují mix čísel, textů a prázdných hodnot ve stejných sloupcích.
    """
    return pd.read_csv(
        RAW_DIR / filename,
        sep=";",
        encoding="utf-8-sig",
        dtype="string"
    )


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sjednotí rozdílné názvy sloupců mezi mailkit.csv a mailkit_2.csv.
    """
    df = df.copy()

    # Očištění názvů sloupců od případných mezer
    df.columns = df.columns.str.strip()

    df = df.rename(columns={
        "id_customer": "id_zakaznika",
        "ID_customer": "id_zakaznika",
    })

    return df


def clean_mailkit(df: pd.DataFrame) -> pd.DataFrame:
    """
    Základní očištění Mailkit dat.
    """
    df = df.copy()

    # Prázdné stringy sjednotíme na missing values
    df = df.replace("", pd.NA)

    # ID zákazníka jako číslo
    df["id_zakaznika"] = pd.to_numeric(
        df["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    # Datumové sloupce převedeme na datetime
    date_columns = [
        "message_date",
        "date_sent",
        "email_date",
    ]

    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(
                df[col],
                format="%d.%m.%Y %H:%M",
                errors="coerce"
            )

    # Textové sloupce očistíme od přebytečných mezer
    text_columns = df.select_dtypes(include=["object", "string"]).columns

    for col in text_columns:
        df[col] = df[col].astype("string").str.strip()

    # Přesun hlavních sloupců na začátek
    priority_columns = [
        "message_date",
        "date_sent",
        "id_zakaznika",
    ]

    priority_columns = [col for col in priority_columns if col in df.columns]
    remaining_columns = [col for col in df.columns if col not in priority_columns]

    df = df[priority_columns + remaining_columns]

    # Seřazení podle data zprávy, data odeslání a zákazníka
    sort_columns = [
        col for col in ["message_date", "date_sent", "id_zakaznika"]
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

    mailkit_1 = load_csv("mailkit.csv")
    mailkit_2 = load_csv("mailkit_2.csv")

    mailkit_1 = normalize_columns(mailkit_1)
    mailkit_2 = normalize_columns(mailkit_2)

    mailkit_all = pd.concat(
        [
            mailkit_1,
            mailkit_2
        ],
        ignore_index=True
    )

    mailkit_all = clean_mailkit(mailkit_all)

    output_path = PROCESSED_DIR / "mailkit_unified.csv"

    mailkit_all.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet řádků: {len(mailkit_all)}")

    print()
    print("Sloupce:")
    print(list(mailkit_all.columns))

    print()
    print("Náhled dat:")
    print(mailkit_all.head(10))

    print()
    print("Počet chybějících hodnot:")
    print(mailkit_all.isna().sum())


if __name__ == "__main__":
    main()