from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RAW_FILES = [
    "mailkit_responses.csv",
    "mailkit_responses_2.csv",
]

MAILKIT_FILE = "mailkit_unified.csv"
OUTPUT_FILE = "mailkit_responses_unified.csv"

EXPECTED_PRIORITY_COLUMNS = [
    "date",
    "id_zakaznika",
    "type",
    "link_type",
    "campaign_name",
    "subject",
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
    print("KONTROLA RAW SOUBORŮ MAILKIT RESPONSES")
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

        customer_columns = [
            col for col in df.columns
            if col.lower() in ["id_customer", "id_zakaznika"]
        ]

        if customer_columns:
            print(f"✅ Sloupec zákazníka nalezen: {customer_columns}")
        else:
            print("⚠️ Sloupec zákazníka v raw souboru není. Bude se dohledávat z Mailkitu.")

        if rows == 0:
            print("⚠️ Soubor nemá žádné řádky.")

    print("\n" + "-" * 80)
    print(f"Celkový počet řádků ve vstupních response souborech: {total_rows}")

    return total_rows


def check_mailkit_lookup_file() -> None:
    print("\n" + "=" * 80)
    print("KONTROLA MAILKIT LOOKUP SOUBORU")
    print("=" * 80)

    path = PROCESSED_DIR / MAILKIT_FILE

    if not path.exists():
        print(f"❌ Soubor neexistuje: {path}")
        print("Nejdřív spusť: python src/prepare_mailkit.py")
        return

    try:
        df = read_csv(path)
    except Exception as e:
        print(f"❌ Soubor se nepodařilo načíst: {e}")
        return

    print("✅ Mailkit soubor existuje a jde načíst.")
    print(f"Počet řádků: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")

    required_columns = ["ID_send", "id_zakaznika"]

    for col in required_columns:
        if col in df.columns:
            missing_count = df[col].isna().sum()
            print(f"✅ {col}: existuje, chybějící hodnoty = {missing_count}")
        else:
            print(f"❌ {col}: chybí")


def check_processed_file(expected_raw_rows: int) -> None:
    print("\n" + "=" * 80)
    print("KONTROLA VÝSTUPNÍHO SOUBORU MAILKIT RESPONSES")
    print("=" * 80)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    if not output_path.exists():
        print(f"❌ Výstupní soubor neexistuje: {output_path}")
        print("Nejdřív spusť: python src/prepare_mailkit_responses.py")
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
        "date",
        "id_zakaznika",
        "type",
        "campaign_name",
        "subject",
        "ID_email",
        "ID_send",
        "ID_message",
        "ID_send_message",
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

    print("\nDohledání id_zakaznika:")

    if "id_zakaznika" in df.columns:
        missing_customer_id = df["id_zakaznika"].isna().sum()
        filled_customer_id = rows - missing_customer_id

        print(f"Řádky s id_zakaznika:    {filled_customer_id}")
        print(f"Řádky bez id_zakaznika:  {missing_customer_id}")

        if missing_customer_id == 0:
            print("✅ Všechny response řádky mají id_zakaznika.")
        else:
            print("⚠️ Některé response řádky stále nemají id_zakaznika.")
    else:
        print("❌ Sloupec id_zakaznika ve výstupu chybí.")

    print("\nChybějící hodnoty ve výstupu:")
    print(df.isna().sum())

    print("\nKontrola datových typů:")
    print(df.dtypes)

    print("\nPočet reakcí podle typu:")
    if "type" in df.columns:
        print(df["type"].value_counts(dropna=False).head(30))
    else:
        print("Sloupec type neexistuje.")

    print("\nPočet reakcí podle link_type:")
    if "link_type" in df.columns:
        print(df["link_type"].value_counts(dropna=False).head(30))
    else:
        print("Sloupec link_type neexistuje.")

    print("\nTop 20 kampaní podle počtu reakcí:")
    if "campaign_name" in df.columns:
        print(df["campaign_name"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec campaign_name neexistuje.")

    print("\nTop 20 subjectů podle počtu reakcí:")
    if "subject" in df.columns:
        print(df["subject"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec subject neexistuje.")

    print("\nPočet reakcí podle země:")
    if "country" in df.columns:
        print(df["country"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec country neexistuje.")

    print("\nPočet reakcí podle prohlížeče:")
    if "browser" in df.columns:
        print(df["browser"].value_counts(dropna=False).head(20))
    else:
        print("Sloupec browser neexistuje.")

    print("\nUkázka prvních 10 řádků:")
    print(df.head(10))

    print("\nUkázka posledních 10 řádků:")
    print(df.tail(10))


def main() -> None:
    print("PROJECT_DIR:", PROJECT_DIR)
    print("RAW_DIR:", RAW_DIR)
    print("PROCESSED_DIR:", PROCESSED_DIR)

    expected_raw_rows = check_raw_files()
    check_mailkit_lookup_file()
    check_processed_file(expected_raw_rows)


if __name__ == "__main__":
    main()