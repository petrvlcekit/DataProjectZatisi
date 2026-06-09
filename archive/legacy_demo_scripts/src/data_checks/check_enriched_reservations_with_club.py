from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RESERVATIONS_INPUT_FILE = "reservations_unified.csv"
ORDERS_INPUT_FILE = "orders_unified.csv"

RESERVATIONS_OUTPUT_FILE = "reservations_enriched.csv"
CUSTOMERS_OUTPUT_FILE = "customers_club_status.csv"

EXPECTED_RESERVATIONS_COLUMNS = [
    "datum",
    "cas",
    "restaurace",
    "id_zakaznika",
    "osoby",
    "stoly",
    "je_v_klubu",
    "segment_puvodni",
    "segment_final",
    "segment_doplneny",
    "zdroj_segmentu",
]

EXPECTED_CUSTOMERS_COLUMNS = [
    "id_zakaznika",
    "je_v_klubu",
    "segment_doplneny",
    "zdroj_segmentu",
    "segment_z_rezervaci",
    "segment_z_objednavek",
    "je_v_orders",
]


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def check_input_files() -> tuple[int | None, int | None]:
    print("=" * 80)
    print("KONTROLA VSTUPNÍCH SOUBORŮ")
    print("=" * 80)

    reservations_rows = None
    orders_rows = None

    input_files = [
        RESERVATIONS_INPUT_FILE,
        ORDERS_INPUT_FILE,
    ]

    for filename in input_files:
        path = PROCESSED_DIR / filename

        print(f"\nSoubor: {filename}")

        if not path.exists():
            print(f"❌ Soubor neexistuje: {path}")
            continue

        try:
            df = read_csv(path)
        except Exception as e:
            print(f"❌ Soubor se nepodařilo načíst: {e}")
            continue

        print("✅ Soubor existuje a jde načíst.")
        print(f"Počet řádků: {len(df)}")
        print(f"Počet sloupců: {df.shape[1]}")
        print(f"Sloupce: {list(df.columns)}")

        if filename == RESERVATIONS_INPUT_FILE:
            reservations_rows = len(df)

            required_columns = ["id_zakaznika", "segment"]
            for col in required_columns:
                if col in df.columns:
                    print(f"✅ {col}: existuje")
                else:
                    print(f"❌ {col}: chybí")

        if filename == ORDERS_INPUT_FILE:
            orders_rows = len(df)

            required_columns = ["id_zakaznika", "segment"]
            for col in required_columns:
                if col in df.columns:
                    print(f"✅ {col}: existuje")
                else:
                    print(f"❌ {col}: chybí")

    return reservations_rows, orders_rows


def check_reservations_enriched(expected_reservations_rows: int | None) -> None:
    print("\n" + "=" * 80)
    print("KONTROLA OBOHACENÝCH REZERVACÍ")
    print("=" * 80)

    path = PROCESSED_DIR / RESERVATIONS_OUTPUT_FILE

    if not path.exists():
        print(f"❌ Soubor neexistuje: {path}")
        print("Nejdřív spusť: python src/enrich_reservations_with_club.py")
        return

    try:
        df = read_csv(path)
    except Exception as e:
        print(f"❌ Soubor se nepodařilo načíst: {e}")
        return

    print("✅ Soubor existuje a jde načíst.")
    print(f"Cesta: {path}")
    print(f"Počet řádků: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")
    print(f"Sloupce: {list(df.columns)}")

    print("\nKontrola počtu řádků:")

    if expected_reservations_rows is None:
        print("⚠️ Nelze porovnat, vstupní reservations_unified.csv nebyl načten.")
    elif len(df) == expected_reservations_rows:
        print("✅ Počet řádků sedí s reservations_unified.csv.")
    else:
        print("⚠️ Počet řádků nesedí.")
        print(f"Vstupní rezervace: {expected_reservations_rows}")
        print(f"Obohacené rezervace: {len(df)}")

    print("\nKontrola prvních sloupců:")

    current_first_columns = list(df.columns[:len(EXPECTED_RESERVATIONS_COLUMNS)])

    if current_first_columns == EXPECTED_RESERVATIONS_COLUMNS:
        print("✅ První sloupce jsou správně seřazené.")
    else:
        print("⚠️ První sloupce nejsou podle očekávání.")
        print(f"Očekáváno: {EXPECTED_RESERVATIONS_COLUMNS}")
        print(f"Aktuálně:  {current_first_columns}")

    print("\nKontrola důležitých sloupců:")

    important_columns = [
        "datum",
        "cas",
        "restaurace",
        "id_zakaznika",
        "je_v_klubu",
        "segment_puvodni",
        "segment_final",
        "segment_doplneny",
        "zdroj_segmentu",
    ]

    for col in important_columns:
        if col not in df.columns:
            print(f"❌ {col}: sloupec chybí")
            continue

        missing_count = df[col].isna().sum()

        if col in ["segment_puvodni", "segment_final", "segment_doplneny", "zdroj_segmentu"]:
            print(f"ℹ️ {col}: chybějící hodnoty = {missing_count}")
        elif missing_count == 0:
            print(f"✅ {col}: bez chybějících hodnot")
        else:
            print(f"⚠️ {col}: počet chybějících hodnot = {missing_count}")

    print("\nKontrola hodnot je_v_klubu:")

    if "je_v_klubu" in df.columns:
        allowed_values = {"ano", "ne"}
        actual_values = set(df["je_v_klubu"].dropna().unique())

        if actual_values.issubset(allowed_values):
            print("✅ je_v_klubu obsahuje jen hodnoty ano/ne.")
        else:
            print("⚠️ je_v_klubu obsahuje neočekávané hodnoty.")
            print(f"Hodnoty: {actual_values}")

        print(df["je_v_klubu"].value_counts(dropna=False))

    print("\nKontrola segment_final vs je_v_klubu:")

    if {"je_v_klubu", "segment_final"}.issubset(df.columns):
        club_without_segment = df[
            (df["je_v_klubu"] == "ano")
            & (df["segment_final"].isna())
        ]

        not_club_with_segment = df[
            (df["je_v_klubu"] == "ne")
            & (df["segment_final"].notna())
        ]

        if len(club_without_segment) == 0:
            print("✅ Každá klubová rezervace má segment_final.")
        else:
            print(f"⚠️ Klubové rezervace bez segment_final: {len(club_without_segment)}")

        if len(not_club_with_segment) == 0:
            print("✅ Rezervace mimo klub nemají segment_final.")
        else:
            print(f"⚠️ Rezervace mimo klub se segment_final: {len(not_club_with_segment)}")

    print("\nPočet rezervací podle restaurace:")
    if "restaurace" in df.columns:
        print(df["restaurace"].value_counts(dropna=False))

    print("\nPočet rezervací podle členství:")
    if "je_v_klubu" in df.columns:
        print(df["je_v_klubu"].value_counts(dropna=False))

    print("\nPočet rezervací podle zdroje segmentu:")
    if "zdroj_segmentu" in df.columns:
        print(df["zdroj_segmentu"].value_counts(dropna=False))

    print("\nTop 30 finálních segmentů:")
    if "segment_final" in df.columns:
        print(df["segment_final"].value_counts(dropna=False).head(30))

    print("\nUkázka rezervací, kde se segment doplnil:")
    if {"segment_puvodni", "segment_final"}.issubset(df.columns):
        enriched_rows = df[
            df["segment_puvodni"].isna()
            & df["segment_final"].notna()
        ]

        print(enriched_rows.head(10))
        print(f"Počet takto doplněných rezervací: {len(enriched_rows)}")

    print("\nUkázka prvních 10 řádků:")
    print(df.head(10))

    print("\nUkázka posledních 10 řádků:")
    print(df.tail(10))


def check_customers_club_status() -> None:
    print("\n" + "=" * 80)
    print("KONTROLA ZÁKAZNICKÉ CLUB TABULKY")
    print("=" * 80)

    path = PROCESSED_DIR / CUSTOMERS_OUTPUT_FILE

    if not path.exists():
        print(f"❌ Soubor neexistuje: {path}")
        print("Nejdřív spusť: python src/enrich_reservations_with_club.py")
        return

    try:
        df = read_csv(path)
    except Exception as e:
        print(f"❌ Soubor se nepodařilo načíst: {e}")
        return

    print("✅ Soubor existuje a jde načíst.")
    print(f"Cesta: {path}")
    print(f"Počet řádků: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")
    print(f"Sloupce: {list(df.columns)}")

    print("\nKontrola prvních sloupců:")

    current_first_columns = list(df.columns[:len(EXPECTED_CUSTOMERS_COLUMNS)])

    if current_first_columns == EXPECTED_CUSTOMERS_COLUMNS:
        print("✅ Sloupce jsou správně seřazené.")
    else:
        print("⚠️ Sloupce nejsou podle očekávání.")
        print(f"Očekáváno: {EXPECTED_CUSTOMERS_COLUMNS}")
        print(f"Aktuálně:  {current_first_columns}")

    print("\nKontrola unikátnosti zákazníků:")

    if "id_zakaznika" in df.columns:
        duplicated_customers = df["id_zakaznika"].duplicated().sum()

        if duplicated_customers == 0:
            print("✅ Každý zákazník je v customers_club_status pouze jednou.")
        else:
            print(f"⚠️ Duplicitní zákazníci: {duplicated_customers}")

    print("\nKontrola důležitých sloupců:")

    important_columns = [
        "id_zakaznika",
        "je_v_klubu",
        "segment_doplneny",
        "zdroj_segmentu",
        "segment_z_rezervaci",
        "segment_z_objednavek",
        "je_v_orders",
    ]

    for col in important_columns:
        if col not in df.columns:
            print(f"❌ {col}: sloupec chybí")
            continue

        missing_count = df[col].isna().sum()

        if col.startswith("segment") or col == "zdroj_segmentu":
            print(f"ℹ️ {col}: chybějící hodnoty = {missing_count}")
        elif missing_count == 0:
            print(f"✅ {col}: bez chybějících hodnot")
        else:
            print(f"⚠️ {col}: počet chybějících hodnot = {missing_count}")

    print("\nKontrola pravidla: každý zákazník z orders_unified je v klubu")

    orders_path = PROCESSED_DIR / ORDERS_INPUT_FILE

    if not orders_path.exists():
        print(f"⚠️ Nelze ověřit, chybí {ORDERS_INPUT_FILE}")
    else:
        orders = read_csv(orders_path)

        orders["id_zakaznika"] = pd.to_numeric(
            orders["id_zakaznika"],
            errors="coerce"
        ).astype("Int64")

        order_customers = (
            orders[["id_zakaznika"]]
            .dropna()
            .drop_duplicates()
        )

        check = order_customers.merge(
            df[["id_zakaznika", "je_v_klubu"]],
            on="id_zakaznika",
            how="left"
        )

        problematic = check[
            (check["je_v_klubu"].isna())
            | (check["je_v_klubu"] != "ano")
        ]

        if len(problematic) == 0:
            print("✅ Všichni zákazníci z orders_unified jsou označeni jako kluboví.")
        else:
            print(f"⚠️ Někteří zákazníci z orders_unified nejsou v klubu: {len(problematic)}")
            print(problematic.head(20))

    print("\nPočet zákazníků podle členství:")
    if "je_v_klubu" in df.columns:
        print(df["je_v_klubu"].value_counts(dropna=False))

    print("\nPočet zákazníků podle zdroje segmentu:")
    if "zdroj_segmentu" in df.columns:
        print(df["zdroj_segmentu"].value_counts(dropna=False))

    print("\nTop 30 zákaznických segmentů:")
    if "segment_doplneny" in df.columns:
        print(df["segment_doplneny"].value_counts(dropna=False).head(30))

    print("\nUkázka prvních 10 řádků:")
    print(df.head(10))

    print("\nUkázka posledních 10 řádků:")
    print(df.tail(10))


def main() -> None:
    print("PROJECT_DIR:", PROJECT_DIR)
    print("PROCESSED_DIR:", PROCESSED_DIR)

    reservations_rows, _ = check_input_files()
    check_reservations_enriched(reservations_rows)
    check_customers_club_status()


if __name__ == "__main__":
    main()