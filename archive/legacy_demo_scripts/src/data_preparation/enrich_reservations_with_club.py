from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RESERVATIONS_FILE = "reservations_unified.csv"
ORDERS_FILE = "orders_unified.csv"

OUTPUT_FILE = "reservations_enriched.csv"
CUSTOMERS_OUTPUT_FILE = "customers_club_status.csv"


def load_processed_csv(filename: str) -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / filename,
        sep=";",
        encoding="utf-8-sig"
    )


def normalize_segment_value(value):
    """Sjednocení segmentu / klubu."""
    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    if value == "":
        return pd.NA

    mapping = {
        "Ano": "ano",
        "Yes": "ano",
        "Self-checked Member": "ano",
        "self-checked member": "ano",
        "SELF-CHECKED MEMBER": "ano",
    }

    return mapping.get(value, value)


def choose_best_segment(segments: pd.Series):
    """
    Vybere nejlepší segment pro zákazníka.

    Logika:
    - pokud existuje konkrétní segment typu 22 ELITE, 21 LOVER, 10 GOLD..., použijeme ho
    - pokud existuje jen obecné 'ano', použijeme 'ano'
    - pokud není nic, vrátíme NA
    """
    clean_segments = (
        segments
        .dropna()
        .astype(str)
        .str.strip()
    )

    clean_segments = clean_segments[clean_segments != ""]

    if clean_segments.empty:
        return pd.NA

    # Preferujeme konkrétní segmenty před obecným "ano"
    specific_segments = clean_segments[clean_segments.str.lower() != "ano"]

    if not specific_segments.empty:
        return specific_segments.value_counts().idxmax()

    return "ano"


def prepare_reservations(reservations: pd.DataFrame) -> pd.DataFrame:
    reservations = reservations.copy()

    reservations["id_zakaznika"] = pd.to_numeric(
        reservations["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    reservations["segment"] = reservations["segment"].apply(normalize_segment_value)

    reservations["datum"] = pd.to_datetime(
        reservations["datum"],
        errors="coerce"
    )

    return reservations


def prepare_orders(orders: pd.DataFrame) -> pd.DataFrame:
    orders = orders.copy()

    orders["id_zakaznika"] = pd.to_numeric(
        orders["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    if "segment" in orders.columns:
        orders["segment"] = orders["segment"].apply(normalize_segment_value)
    else:
        orders["segment"] = pd.NA

    return orders


def create_customer_club_lookup(
    reservations: pd.DataFrame,
    orders: pd.DataFrame
) -> pd.DataFrame:
    """
    Vytvoří zákaznický lookup:
    id_zakaznika, segment_doplneny, je_v_klubu, zdroj_segmentu
    """

    # Segmenty z rezervací
    reservation_segments = (
        reservations
        .dropna(subset=["id_zakaznika"])
        .groupby("id_zakaznika")["segment"]
        .apply(choose_best_segment)
        .reset_index()
        .rename(columns={"segment": "segment_z_rezervaci"})
    )

    # Segmenty z objednávek
    order_segments = (
        orders
        .dropna(subset=["id_zakaznika"])
        .groupby("id_zakaznika")["segment"]
        .apply(choose_best_segment)
        .reset_index()
        .rename(columns={"segment": "segment_z_objednavek"})
    )

    # Všichni zákazníci, kteří jsou v objednávkách
    customers_in_orders = (
        orders[["id_zakaznika"]]
        .dropna()
        .drop_duplicates()
        .copy()
    )

    customers_in_orders["je_v_orders"] = True

    # Všichni zákazníci z rezervací
    customers_in_reservations = (
        reservations[["id_zakaznika"]]
        .dropna()
        .drop_duplicates()
        .copy()
    )

    # Spojení všech zákazníků
    customers = pd.concat(
        [
            customers_in_reservations,
            customers_in_orders[["id_zakaznika"]]
        ],
        ignore_index=True
    ).drop_duplicates()

    customers = customers.merge(
        reservation_segments,
        on="id_zakaznika",
        how="left"
    )

    customers = customers.merge(
        order_segments,
        on="id_zakaznika",
        how="left"
    )

    customers = customers.merge(
        customers_in_orders,
        on="id_zakaznika",
        how="left"
    )

    customers["je_v_orders"] = customers["je_v_orders"].fillna(False)

    # Finální segment:
    # 1. segment z rezervací
    # 2. segment z objednávek
    # 3. pokud je v objednávkách, ale bez segmentu, dáme "ano"
    customers["segment_doplneny"] = customers["segment_z_rezervaci"]

    customers["segment_doplneny"] = customers["segment_doplneny"].fillna(
        customers["segment_z_objednavek"]
    )

    customers.loc[
        customers["segment_doplneny"].isna() & customers["je_v_orders"],
        "segment_doplneny"
    ] = "ano"

    customers["je_v_klubu"] = customers["segment_doplneny"].notna()

    # Zdroj segmentu
    customers["zdroj_segmentu"] = pd.NA

    customers.loc[
        customers["segment_z_rezervaci"].notna(),
        "zdroj_segmentu"
    ] = "rezervace"

    customers.loc[
        customers["segment_z_rezervaci"].isna()
        & customers["segment_z_objednavek"].notna(),
        "zdroj_segmentu"
    ] = "objednavky"

    customers.loc[
        customers["segment_z_rezervaci"].isna()
        & customers["segment_z_objednavek"].isna()
        & customers["je_v_orders"],
        "zdroj_segmentu"
    ] = "objednavky_bez_segmentu"

    customers["je_v_klubu"] = customers["je_v_klubu"].map({
        True: "ano",
        False: "ne"
    })

    customers = customers[
        [
            "id_zakaznika",
            "je_v_klubu",
            "segment_doplneny",
            "zdroj_segmentu",
            "segment_z_rezervaci",
            "segment_z_objednavek",
            "je_v_orders"
        ]
    ]

    return customers


def enrich_reservations(
    reservations: pd.DataFrame,
    customer_lookup: pd.DataFrame
) -> pd.DataFrame:
    reservations = reservations.copy()

    reservations = reservations.merge(
        customer_lookup[
            [
                "id_zakaznika",
                "je_v_klubu",
                "segment_doplneny",
                "zdroj_segmentu"
            ]
        ],
        on="id_zakaznika",
        how="left"
    )

    # Zachováme původní segment a vytvoříme finální segment
    reservations = reservations.rename(columns={
        "segment": "segment_puvodni"
    })

    reservations["segment_final"] = reservations["segment_puvodni"]

    reservations["segment_final"] = reservations["segment_final"].fillna(
        reservations["segment_doplneny"]
    )

    reservations["je_v_klubu"] = reservations["je_v_klubu"].fillna("ne")

    # Pořadí sloupců
    priority_columns = [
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

    remaining_columns = [
        col for col in reservations.columns
        if col not in priority_columns
    ]

    reservations = reservations[priority_columns + remaining_columns]

    reservations = reservations.sort_values(
        by=["datum", "cas", "id_zakaznika"],
        ascending=True
    ).reset_index(drop=True)

    return reservations


def main() -> None:
    print("Načítám data...")

    reservations = load_processed_csv(RESERVATIONS_FILE)
    orders = load_processed_csv(ORDERS_FILE)

    reservations = prepare_reservations(reservations)
    orders = prepare_orders(orders)

    print(f"Rezervace: {len(reservations)} řádků")
    print(f"Objednávky: {len(orders)} řádků")

    customer_lookup = create_customer_club_lookup(
        reservations=reservations,
        orders=orders
    )

    reservations_enriched = enrich_reservations(
        reservations=reservations,
        customer_lookup=customer_lookup
    )

    reservations_output_path = PROCESSED_DIR / OUTPUT_FILE
    customers_output_path = PROCESSED_DIR / CUSTOMERS_OUTPUT_FILE

    reservations_enriched.to_csv(
        reservations_output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    customer_lookup.to_csv(
        customers_output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Obohacené rezervace uloženy do: {reservations_output_path}")
    print(f"Zákaznický club lookup uložen do: {customers_output_path}")

    print()
    print("Počet rezervací podle členství:")
    print(reservations_enriched["je_v_klubu"].value_counts(dropna=False))

    print()
    print("Počet rezervací podle finálního segmentu:")
    print(reservations_enriched["segment_final"].value_counts(dropna=False).head(30))

    print()
    print("Počet zákazníků podle členství:")
    print(customer_lookup["je_v_klubu"].value_counts(dropna=False))

    print()
    print("Počet zákazníků podle zdroje segmentu:")
    print(customer_lookup["zdroj_segmentu"].value_counts(dropna=False))

    print()
    print("Náhled obohacených rezervací:")
    print(reservations_enriched.head(10))


if __name__ == "__main__":
    main()