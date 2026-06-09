from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RAW_FILES = [
    "mailkit.csv",
    "mailkit_2.csv",
]

OUTPUT_FILE = "mailkit_unified.csv"

EXPECTED_PRIORITY_COLUMNS = [
    "message_date",
    "date_sent",
    "id_zakaznika",
]


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def check_raw_files() -> int:
    print("=" * 80)
    print("KONTROLA RAW SOUBORŮ MAILKIT")
    print("=" * 80)

    total_rows = 0

    for filename in RAW_FILES:
        path = RAW_DIR / filename

        print(f"\nSoubor: {filename}")

        if not path.exists():
            print("❌ Soubor neexistuje.")
            continue

        try:
            df = read_csv(path)
        except Exception as e:
            print(f"❌ Soubor se nepodařilo načíst: {e}")
            continue

        rows, cols = df.shape
        total_rows += rows

        print("✅ Soubor existuje a jde načíst.")
        print(f"Počet řádků: {rows}")
        print(f"Počet sloupců: {cols}")
        print(f"Sloupce: {list(df.columns)}")

        if rows == 0:
            print("⚠️ Soubor nemá žádné řádky.")

        customer_cols = [col for col in df.columns if col.lower() == "id_customer"]

        if customer_cols:
            print(f"✅ Sloupec zákazníka nalezen: {customer_cols}")
        else:
            print("⚠️ Nebyl nalezen sloupec id_customer / ID_customer.")

    print("\n" + "-" * 80)
    print(f"Celkový počet řádků ve vstupních Mailkit souborech: {total_rows}")

    return total_rows


def check_processed_file(expected_raw_rows: int) -> None:
    print("\n" + "=" * 80)
    print("KONTROLA VÝSTUPNÍHO SOUBORU MAILKIT")
    print("=" * 80)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    if not output_path.exists():
        print(f"❌ Výstupní soubor neexistuje: {output_path}")
        print("Nejdřív spusť: python src/prepare_mailkit.py")
        return

    try:
        df = read_csv(output_path)
    except Exception as e:
        print(f"❌ Výstupní soubor se nepodařilo načíst: {e}")
        return

    rows, cols = df.shape

    print("✅ Výstupní soubor existuje a jde načíst.")
    print(f"Cesta: {output_path}")
    print(f"Počet řádků: {rows}")
    print(f"Počet sloupců: {cols}")
    print(f"Sloupce: {list(df.columns)}")

    print("\nKontrola počtu řádků:")

    if rows == expected_raw_rows:
        print("✅ Počet řádků sedí se součtem vstupních souborů.")
    else:
        print("⚠️ Počet řádků nesedí.")
        print(f"Řádky ve vstupech: {expected_raw_rows}")
        print(f"Řádky ve výstupu:  {rows}")

    print("\nKontrola prvních sloupců:")

    current_first_columns = list(df.columns[:len(EXPECTED_PRIORITY_COLUMNS)])

    if current_first_columns == EXPECTED_PRIORITY_COLUMNS:
        print("✅ První sloupce jsou správně seřazené.")
    else:
        print("⚠️ První sloupce nejsou podle očekávání.")
        print(f"Očekáváno: {EXPECTED_PRIORITY_COLUMNS}")
        print(f"Aktuálně:  {current_first_columns}")

    print("\nKontrola důležitých sloupců:")

    important_columns = [
        "message_date",
        "date_sent",
        "id_zakaznika",
        "ID_email",
        "ID_send",
        "campaign_name",
        "subject",
        "message_status",
    ]

    for col in important_columns:
        if col not in df.columns:
            print(f"❌ {col}: sloupec chybí")
            continue

        missing_count = df[col].isna().sum()

        if missing_count == 0:
            print(f"✅ {col}: bez chybějících hodnot")
        else:
            print(f"⚠️ {col}: počet chybějících hodnot = {missing_count}")

    print("\nChybějící hodnoty ve výstupu:")
    print(df.isna().sum())

    print("\nKontrola datových typů:")
    print(df.dtypes)

    print("\nPočet řádků podle message_status:")
    if "message_status" in df.columns:
        print(df["message_status"].value_counts(dropna=False).head(30))
    else:
        print("Sloupec message_status neexistuje.")

    print("\nPočet řádků podle type_message:")
    if "type_message" in df.columns:
        print(df["type_message"].value_counts(dropna=False).head(30))
    else:
        print("Sloupec type_message neexistuje.")

    print("\nTop 20 kampaní podle počtu:")
    if "campaign_name" in df.columns:
        print(df["campaign_name"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec campaign_name neexistuje.")

    print("\nTop 20 subjectů podle počtu:")
    if "subject" in df.columns:
        print(df["subject"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec subject neexistuje.")

    print("\nPočet řádků podle země:")
    if "s_country" in df.columns:
        print(df["s_country"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec s_country neexistuje.")

    print("\nPočet řádků podle prohlížeče:")
    if "s_browser" in df.columns:
        print(df["s_browser"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec s_browser neexistuje.")

    print("\nUkázka prvních 10 řádků:")
    print(df.head(10))

    print("\nUkázka posledních 10 řádků:")
    print(df.tail(10))


def main() -> None:
    print("PROJECT_DIR:", PROJECT_DIR)
    print("RAW_DIR:", RAW_DIR)
    print("PROCESSED_DIR:", PROCESSED_DIR)

    expected_raw_rows = check_raw_files()
    check_processed_file(expected_raw_rows)


if __name__ == "__main__":
    main()