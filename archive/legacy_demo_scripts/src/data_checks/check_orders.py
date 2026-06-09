from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RAW_FILES = [
    "objednavky.csv",
    "objednavky_2.csv",
]

OUTPUT_FILE = "orders_unified.csv"

EXPECTED_OUTPUT_COLUMNS = [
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
    "NumberOfCovers",
]


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, sep=";", encoding="utf-8-sig")


def check_raw_files() -> int:
    print("=" * 80)
    print("KONTROLA RAW SOUBORŮ OBJEDNÁVEK")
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

    print("\n" + "-" * 80)
    print(f"Celkový počet řádků ve vstupních souborech objednávek: {total_rows}")

    return total_rows


def check_processed_file(expected_raw_rows: int) -> None:
    print("\n" + "=" * 80)
    print("KONTROLA VÝSTUPNÍHO SOUBORU OBJEDNÁVEK")
    print("=" * 80)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    if not output_path.exists():
        print(f"❌ Výstupní soubor neexistuje: {output_path}")
        print("Nejdřív spusť: python src/prepare_orders.py")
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

    print("\nKontrola sloupců:")

    if list(df.columns) == EXPECTED_OUTPUT_COLUMNS:
        print("✅ Sloupce sedí přesně podle očekávání.")
    else:
        print("⚠️ Sloupce nesedí přesně podle očekávání.")
        print(f"Očekávané sloupce: {EXPECTED_OUTPUT_COLUMNS}")
        print(f"Aktuální sloupce:   {list(df.columns)}")

    print("\nKontrola počtu řádků:")

    if rows == expected_raw_rows:
        print("✅ Počet řádků sedí se součtem vstupních souborů.")
    else:
        print("⚠️ Počet řádků nesedí.")
        print(f"Řádky ve vstupech: {expected_raw_rows}")
        print(f"Řádky ve výstupu:  {rows}")

    print("\nChybějící hodnoty ve výstupu:")
    print(df.isna().sum())

    print("\nKontrola důležitých sloupců:")

    important_columns = [
        "datum",
        "id_zakaznika",
        "ucet",
        "source_key",
        "polozka",
        "utrata",
    ]

    for col in important_columns:
        missing_count = df[col].isna().sum()

        if missing_count == 0:
            print(f"✅ {col}: bez chybějících hodnot")
        else:
            print(f"⚠️ {col}: počet chybějících hodnot = {missing_count}")

    print("\nKontrola datových typů:")
    print(df.dtypes)

    print("\nPočet řádků podle segmentu:")
    print(df["segment"].value_counts(dropna=False).head(20))

    print("\nPočet řádků podle města:")
    print(df["mesto"].value_counts(dropna=False).head(20))

    print("\nPočet řádků podle obed_vecere:")
    print(df["obed_vecere"].value_counts(dropna=False))

    print("\nSouhrn útraty:")
    print(df["utrata"].describe())

    print("\nTop 20 položek podle počtu výskytů:")
    print(df["polozka"].value_counts(dropna=False).head(20))

    print("\nTop 20 účtů podle počtu položek:")
    print(df["ucet"].value_counts(dropna=False).head(20))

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