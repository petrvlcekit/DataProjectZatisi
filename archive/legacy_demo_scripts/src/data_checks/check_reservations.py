from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RAW_FILES = [
    "rezervace.csv",
    "rezervace_2.csv",
    "rezervace_3.csv",
    "rezervace_4.csv",
    "rezervace_5.csv",
]

OUTPUT_FILE = "reservations_unified.csv"

EXPECTED_OUTPUT_COLUMNS = [
    "datum",
    "cas",
    "restaurace",
    "id_zakaznika",
    "osoby",
    "stoly",
    "segment",
]


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, sep=";", encoding="utf-8-sig")


def check_raw_files() -> int:
    print("=" * 80)
    print("KONTROLA RAW SOUBORŮ")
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
    print(f"Celkový počet řádků ve vstupních rezervačních souborech: {total_rows}")

    return total_rows


def check_processed_file(expected_raw_rows: int) -> None:
    print("\n" + "=" * 80)
    print("KONTROLA VÝSTUPNÍHO SOUBORU")
    print("=" * 80)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    if not output_path.exists():
        print(f"❌ Výstupní soubor neexistuje: {output_path}")
        print("Nejdřív spusť: python src/prepare_reservations.py")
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

    important_columns = ["datum", "cas", "restaurace", "id_zakaznika", "osoby"]

    for col in important_columns:
        missing_count = df[col].isna().sum()

        if missing_count == 0:
            print(f"✅ {col}: bez chybějících hodnot")
        else:
            print(f"⚠️ {col}: počet chybějících hodnot = {missing_count}")

    print("\nPočet řádků podle restaurace:")
    print(df["restaurace"].value_counts(dropna=False))

    print("\nPočet řádků podle segmentu / klubu:")
    print(df["segment"].value_counts(dropna=False).head(20))

    print("\nKontrola nově doplněných souborů podle restaurace:")

    df["datum_datetime"] = pd.to_datetime(
        df["datum"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    vzatisi_march_2025 = df[
        (df["restaurace"] == "V Zátiší")
        & (df["datum_datetime"].dt.year == 2025)
        & (df["datum_datetime"].dt.month == 3)
    ]

    mlynec_june_2024 = df[
        (df["restaurace"] == "Mlýnec")
        & (df["datum_datetime"].dt.year == 2024)
        & (df["datum_datetime"].dt.month == 6)
    ]

    print(f"V Zátiší, březen 2025: {len(vzatisi_march_2025)} řádků")
    print(f"Mlýnec, červen 2024:   {len(mlynec_june_2024)} řádků")

    df = df.drop(columns=["datum_datetime"])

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