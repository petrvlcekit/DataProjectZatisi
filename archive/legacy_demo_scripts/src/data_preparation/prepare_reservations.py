from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def load_csv(filename: str) -> pd.DataFrame:
    """Načte CSV soubor ze složky data/raw."""
    return pd.read_csv(
        RAW_DIR / filename,
        sep=";",
        encoding="utf-8-sig"
    )


def prepare_reservations_1() -> pd.DataFrame:
    """
    Připraví soubor rezervace.csv

    Původní sloupce:
    Restaurant;Date;Time;Guests;Status;Table;Segment;ID
    """
    df = load_csv("rezervace.csv")

    datetime_col = pd.to_datetime(
        df["Date"].astype(str) + " " + df["Time"].astype(str),
        format="%d.%m.%Y %H:%M:%S",
        errors="coerce"
    )

    result = pd.DataFrame({
        "datum": datetime_col.dt.date,
        "cas": datetime_col.dt.time,
        "restaurace": df["Restaurant"],
        "id_zakaznika": df["ID"],
        "osoby": df["Guests"],
        "stoly": df["Table"],
        "segment": df["Segment"]
    })

    return result


def prepare_reservations_2() -> pd.DataFrame:
    """
    Připraví soubor rezervace_2.csv

    Původní sloupce:
    Datum;Osoby;Stoly;Status;Klub;Restaurace;ID_customer
    """
    df = load_csv("rezervace_2.csv")

    datetime_col = pd.to_datetime(
        df["Datum"],
        format="%d.%m.%Y %H:%M",
        errors="coerce"
    )

    result = pd.DataFrame({
        "datum": datetime_col.dt.date,
        "cas": datetime_col.dt.time,
        "restaurace": df["Restaurace"],
        "id_zakaznika": df["ID_customer"],
        "osoby": df["Osoby"],
        "stoly": df["Stoly"],
        "segment": df["Klub"]
    })

    return result


def prepare_reservations_3() -> pd.DataFrame:
    """
    Připraví soubor rezervace_3.csv

    Původní sloupce:
    Datum a čas;Osoby;Stoly;Stav;Klub;ID_customer

    Tento soubor nemá restauraci, proto se automaticky doplní:
    V Zátiší
    """
    df = load_csv("rezervace_3.csv")

    datetime_col = pd.to_datetime(
        df["Datum a čas"],
        format="%d.%m.%Y %H:%M",
        errors="coerce"
    )

    result = pd.DataFrame({
        "datum": datetime_col.dt.date,
        "cas": datetime_col.dt.time,
        "restaurace": "V Zátiší",
        "id_zakaznika": df["ID_customer"],
        "osoby": df["Osoby"],
        "stoly": df["Stoly"],
        "segment": df["Klub"]
    })

    return result


def prepare_reservations_4() -> pd.DataFrame:
    """
    Připraví soubor rezervace_4.csv

    Původní sloupce:
    Datum a čas;Osoby;ID

    Tento soubor nemá restauraci, proto se automaticky doplní:
    V Zátiší
    """
    df = load_csv("rezervace_4.csv")

    datetime_col = pd.to_datetime(
        df["Datum a čas"],
        format="%d.%m.%Y %H:%M",
        errors="coerce"
    )

    result = pd.DataFrame({
        "datum": datetime_col.dt.date,
        "cas": datetime_col.dt.time,
        "restaurace": "V Zátiší",
        "id_zakaznika": df["ID"],
        "osoby": df["Osoby"],
        "stoly": pd.NA,
        "segment": pd.NA
    })

    return result


def prepare_reservations_5() -> pd.DataFrame:
    """
    Připraví soubor rezervace_5.csv

    Původní sloupce:
    Datum a čas;Osoby;ID klíč;Jazyk

    Tento soubor nemá restauraci, proto se automaticky doplní:
    Mlýnec

    Sloupec Jazyk zatím neukládáme do sjednocené tabulky,
    protože v původní struktuře rezervací není.
    """
    df = load_csv("rezervace_5.csv")

    datetime_col = pd.to_datetime(
        df["Datum a čas"],
        format="%d.%m.%Y %H:%M",
        errors="coerce"
    )

    result = pd.DataFrame({
        "datum": datetime_col.dt.date,
        "cas": datetime_col.dt.time,
        "restaurace": "Mlýnec",
        "id_zakaznika": df["ID klíč"],
        "osoby": df["Osoby"],
        "stoly": pd.NA,
        "segment": pd.NA
    })

    return result


def clean_reservations(df: pd.DataFrame) -> pd.DataFrame:
    """Základní sjednocení datových typů a očištění hodnot."""
    df = df.copy()

    # Prázdné hodnoty sjednotíme
    df = df.replace("", pd.NA)

    # Číselné sloupce
    df["id_zakaznika"] = pd.to_numeric(
        df["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    df["osoby"] = pd.to_numeric(
        df["osoby"],
        errors="coerce"
    ).astype("Int64")

    # Textové sloupce očistíme od přebytečných mezer
    text_columns = ["restaurace", "stoly", "segment"]

    for col in text_columns:
        df[col] = df[col].astype("string").str.strip()

    # Sjednocení hodnot ve sloupci segment / klub
    df["segment"] = df["segment"].replace({
        "Ano": "ano",
        "Yes": "ano",
        "Self-checked Member": "ano"
    })

    # Seřazení sloupců
    df = df[
        [
            "datum",
            "cas",
            "restaurace",
            "id_zakaznika",
            "osoby",
            "stoly",
            "segment"
        ]
    ]

    # Seřazení řádků podle data a času
    df = df.sort_values(
        by=["datum", "cas"],
        ascending=True
    ).reset_index(drop=True)

    return df


def main() -> None:
    reservations_1 = prepare_reservations_1()
    reservations_2 = prepare_reservations_2()
    reservations_3 = prepare_reservations_3()
    reservations_4 = prepare_reservations_4()
    reservations_5 = prepare_reservations_5()

    reservations_all = pd.concat(
        [
            reservations_1,
            reservations_2,
            reservations_3,
            reservations_4,
            reservations_5
        ],
        ignore_index=True
    )

    reservations_all = clean_reservations(reservations_all)

    output_path = PROCESSED_DIR / "reservations_unified.csv"

    reservations_all.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print("Hotovo.")
    print(f"Soubor uložen do: {output_path}")
    print(f"Počet řádků: {len(reservations_all)}")
    print()
    print("Náhled dat:")
    print(reservations_all.head(10))


if __name__ == "__main__":
    main()