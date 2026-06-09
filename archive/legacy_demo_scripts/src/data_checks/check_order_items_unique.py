from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
REPORTS_DIR = PROJECT_DIR / "reports" / "outputs"

ORDERS_FILE = "orders_unified.csv"
OUTPUT_FILE = "unique_order_items.csv"


def load_orders() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / ORDERS_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    orders = load_orders()

    if "polozka" not in orders.columns:
        raise ValueError("Ve souboru orders_unified.csv chybí sloupec 'polozka'.")

    orders["polozka"] = orders["polozka"].astype("string").str.strip()

    unique_items = (
        orders["polozka"]
        .dropna()
        .value_counts()
        .reset_index()
    )

    unique_items.columns = ["polozka", "pocet_vyskytu"]

    output_path = REPORTS_DIR / OUTPUT_FILE

    unique_items.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print("=" * 80)
    print("UNIKÁTNÍ POLOŽKY Z OBJEDNÁVEK")
    print("=" * 80)

    print(f"Počet řádků v orders_unified.csv: {len(orders)}")
    print(f"Počet unikátních položek: {len(unique_items)}")
    print(f"Výstup uložen do: {output_path}")

    print()
    print("Top 100 nejčastějších položek:")
    print(unique_items.head(100).to_string(index=False))

    print()
    print("Všechny unikátní položky jsou uložené v CSV:")
    print(output_path)


if __name__ == "__main__":
    main()