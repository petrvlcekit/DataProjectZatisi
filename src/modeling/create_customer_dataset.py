from pathlib import Path
import re
import unicodedata

import pandas as pd
import numpy as np


# LEGACY / REFERENCE SCRIPT
# Generated the original CSV-based training dataset used by the demo model artifacts.
# Not called by the current DuckDB refresh pipeline.
# Current runtime scoring lives in score_customers_from_features.py.

PROJECT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RESERVATIONS_FILE = "reservations_enriched.csv"
ORDERS_FILE = "orders_unified.csv"
MAILKIT_FILE = "mailkit_unified.csv"
MAILKIT_RESPONSES_FILE = "mailkit_responses_unified.csv"
MAILKIT_BOUNCE_FILE = "mailkit_bounce_responses_unified.csv"

OUTPUT_FILE = "customer_model_dataset.csv"

# Nastavení targetu
CUTOFF_DATE = pd.Timestamp("2025-10-01")
PREDICTION_WINDOW_DAYS = 180


def load_csv(filename: str) -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / filename,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def safe_load_csv(filename: str) -> pd.DataFrame:
    path = PROCESSED_DIR / filename

    if not path.exists():
        print(f"⚠️ Soubor neexistuje, přeskakuji: {filename}")
        return pd.DataFrame()

    return load_csv(filename)


def most_common_value(series: pd.Series):
    series = series.dropna()

    if series.empty:
        return pd.NA

    return series.value_counts().idxmax()


def get_time_segment(hour):
    """
    Rozdělí hodinu rezervace do časového úseku.
    """
    if pd.isna(hour):
        return pd.NA

    hour = int(hour)

    if 7 <= hour < 11:
        return "rano"
    elif 11 <= hour < 15:
        return "obed"
    elif 15 <= hour < 18:
        return "odpoledne"
    elif 18 <= hour < 22:
        return "vecere"
    elif 22 <= hour <= 23:
        return "pozdni_vecer"
    else:
        return "noc"


def normalize_item_text(value) -> str:
    """
    Normalizace názvu položky:
    - lowercase
    - odstranění diakritiky
    - odstranění technických poznámek typu NEPOUŽÍVAT
    - sjednocení mezer
    """
    if pd.isna(value):
        return ""

    text = str(value).lower().strip()

    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))

    # technické poznámky
    text = text.replace("nepouzivat", " ")
    text = text.replace("nnpouzivat", " ")
    text = text.replace("npouzivat", " ")
    text = text.replace("npožívat", " ")
    text = text.replace("smazat", " ")
    text = text.replace("spatna cena", " ")
    text = text.replace("stara cena", " ")

    # časté nulové / interní příznaky
    text = re.sub(r"\b0,-\b", " ", text)
    text = re.sub(r"\b0,-", " ", text)
    text = re.sub(r"\b1,-\b", " ", text)

    # odstranění měsíců/roků, které nejsou pro kategorii moc důležité
    text = re.sub(r"\b\d{1,2}/\d{4}\b", " ", text)
    text = re.sub(r"\b\d{4}\b", " ", text)
    text = re.sub(r"\b\d{1,2}/\d{2}\b", " ", text)

    # sjednocení mezer
    text = re.sub(r"\s+", " ", text).strip()

    return text


def contains_any(text: str, keywords: list[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def categorize_order_item(item_name):
    """
    Kategorizace položek z orders_unified.csv.

    Cílem není účetně dokonale roztřídit každou položku,
    ale vytvořit smysluplné behaviorální kategorie pro churn model.
    """
    item = normalize_item_text(item_name)

    if item == "":
        return "nezname"

    # ------------------------------------------------------------
    # Technické / servisní / neproduktové položky
    # ------------------------------------------------------------
    if contains_any(item, [
        "sleva", "doplatek", "priplatek", "zaloha", "service charge",
        "korkovne", "pronajem", "ozvuceni", "tip", "domark",
        "voucher", "koupe voucheru", "prodej voucher", "kvetiny",
        "kytice", "happy birthday", "happy anniversary", "happy honeymoon",
        "congratulation", "engagement", "krasne vyroci", "luxusni poteseni",
        "taxi", "service", "doplatek excluzivita", "zaloha +", "zaloha -"
    ]):
        return "servis_voucher_doplatek"

    # ------------------------------------------------------------
    # Brunch / lunch / menu typy
    # ------------------------------------------------------------
    if "brunch" in item:
        if contains_any(item, [
            "vino", "vina", "wine", "pairing", "champagne",
            "bez vin", "menu vina"
        ]):
            return "brunch_napoje"
        return "brunch"

    if contains_any(item, [
        "lunch", "obedovka", "obedove menu", "obed 2chody", "obed 3chody",
        "obed 2 chody", "obed 3 chody", "obedove", "obedove menu 2ch",
        "obedove menu 3ch", "alacarte hlavni jidlo obedovka",
        "alacarte predkrm obedovka"
    ]):
        return "lunch_obed"

    if contains_any(item, [
        "degustacni menu", "deg. menu", "deg menu", "ceske degustacni menu",
        "ceska degustace", "zatissi degustace", "zatisi degustace",
        "lokalni degustace", "degustace 3 chody", "degustace 5 chodu",
        "degustace 7 chodu", "degustace 3 chod", "degustace 5 chod",
        "degustace 7 chod", "valentynske menu", "vanocni degustacni menu",
        "silvestrovske menu", "menu oldrich", "pokuseni v zatisi",
        "all inclusive menu", "degustace", "deg_", "deg "
    ]):
        return "degustacni_menu"

    if contains_any(item, [
        "vinne parovani", "wine pairing", "degustacni vina",
        "degustacni vina", "vino k deg", "vina k deg", "steak wine pairing",
        "valentynske parovani", "vanocni parovani", "wp ",
        "wp vino", "parovani 5 chodu", "parovani 4 chody",
        "parovani 3 chody", "pairing"
    ]):
        return "vinne_parovani"

    if contains_any(item, [
        "nealko pairing", "nealko parovani", "nealko napojovy balicek",
        "napojovy balicek", "napojovy balicek extra", "beverage",
        "beverage lunch", "beverage dinner"
    ]):
        return "napojovy_balicek"

    if contains_any(item, [
        "festivalove menu", "festival menu", "letni festival", "zimni festival",
        "jarni festival", "restaurant week", " rw", "festival"
    ]):
        return "festival_menu"

    if contains_any(item, [
        "steak menu", "steak. menu", "steak trio", "tartar trio", "tatar trio",
        "dezert trio", "menu bar", "menu kuchyn", "menu 835", "menu 935",
        "dinner 3course", "menu b", "menu b.", "menu oldrich",
        "vegetarianske menu", "valentyn", "silvestr", "menu"
    ]):
        return "menu_obecne"

    # ------------------------------------------------------------
    # Voda
    # ------------------------------------------------------------
    if contains_any(item, [
        "purezza", "voda", "perrier", "aqua panna", "mineralka",
        "perliv", "neperliv", "water", "mineralk"
    ]):
        return "voda"

    # ------------------------------------------------------------
    # Káva / čaj
    # ------------------------------------------------------------
    if contains_any(item, [
        "espresso", "expresso", "ristretto", "ristreto", "lungo",
        "cappuccino", "kapucino", "latte", "macchiato", "flat white",
        "americano", "prekapavana kava", "filtrovana kava",
        "videnska", "irska kava", "decaf", "decaff", "kava",
        "coffee", "horka cokolada", "ledova kava"
    ]):
        return "kava"

    if contains_any(item, [
        "caj", "tea", "sencha", "earl grey", "english breakfast",
        "rooibos", "camomile", "jasmine", "dragon", "mata", "zazvor",
        "ginseng", "oolong", "matcha", "sakura", "sweet passion"
    ]):
        return "caj"

    # ------------------------------------------------------------
    # Nealko, limonády, juice
    # ------------------------------------------------------------
    if contains_any(item, [
        "limonada", "limo", "citronada", "malina limonada",
        "mango limonada", "visen limonada", "okurka limonada",
        "zazvor skorice limonada", "cola", "coca", "coca-cola",
        "sprite", "fanta", "tonic", "ginger ale", "ginger beer",
        "birell", "crodino", "nealko", "kombucha", "vir-gin",
        "virgin", "stormy free", "free gin tonic", "belini nealko",
        "revine nealko", "riesling nealko", "sekt nealko", "n/a",
        "alcohol-free", "no aperol", "pfanner", "tonic fever",
        "non alcoholic"
    ]):
        return "nealko"

    if contains_any(item, [
        "juice", "dzus", "fresh", "pomeranc", "pomerancovy",
        "jablecny juice", "jahodovy juice", "grepovy juice",
        "multivitaminovy", "ananasovy", "tomato", "brusinkovy",
        "fresh pomeranc", "cerstvy pomeranc"
    ]):
        return "juice"

    # ------------------------------------------------------------
    # Pivo
    # ------------------------------------------------------------
    if contains_any(item, [
        "pivo", "pilsner", "plzen", "urquell", "kozel", "lager", "beer"
    ]):
        return "pivo"

    # ------------------------------------------------------------
    # Šumivá vína / champagne / prosecco
    # ------------------------------------------------------------
    if contains_any(item, [
        "champagne", "sampanske", "champange", "legras", "rl legras",
        "prosecco", "prosseco", "canevel", "canavel", "bortolomiol",
        "cremant", "cava", "sekt", "franciacorta", "bollinger",
        "roederer", "taittinger", "drappier", "drapier", "gruet",
        "billecart", "dom perignon", "jacquart", "philipponnat",
        "ventura soler", "berlucchi", "petnat", "pet-nat",
        "wd champagne", "wd prosecco", "sklenka champagne",
        "sklenicka champagne", "bdb", "blanc de blancs", "brut"
    ]):
        return "vino_sumive"

    # ------------------------------------------------------------
    # Víno růžové / oranžové
    # ------------------------------------------------------------
    if contains_any(item, [
        "rose", "rosé", "ruzove", "ruzovy", "la rosa", "vin de orange",
        "orange", "alsace vin orange", "frankovka rose", "trkmanska",
        "minuty", "petnat rose", "rose trkmanska"
    ]):
        return "vino_rose_oranzove"

    # ------------------------------------------------------------
    # Bílé víno
    # ------------------------------------------------------------
    if contains_any(item, [
        "chardonnay", "sauvignon", "riesling", "ryzlink", "ryzling",
        "veltlin", "veltlinske", "gruner", "gruener", "gv ",
        "gavi", "chablis", "soave", "pinot gris", "pinot grigio",
        "rulandske sede", "palava", "tramin", "hibernal",
        "sancerre", "albarino", "silvaner", "sylvaner", "arneis",
        "lugana", "rully", "puligny", "meursault", "gewurz",
        "gewurtz", "muscadet", "assyrtiko", "pinot blanc",
        "weisser burgunder", "neuburske", "muller thurgau",
        "moscato", "kabir", "monbazillac", "slamova", "gunderloch",
        "sonberk", "thaya", "fabig", "oulehla", "nepras", "mikros",
        "riesling eva", "rv mikros", "rv lunch", "house white wine",
        "chablis", "pouilly", "riesling", "white wine", "bile vino"
    ]):
        return "vino_bile"

    # ------------------------------------------------------------
    # Červené víno
    # ------------------------------------------------------------
    if contains_any(item, [
        "pinot noir", "frankovka", "merlot", "cabernet", "primitivo",
        "barolo", "barbera", "brunello", "chianti", "rioja", "malbec",
        "syrah", "garnacha", "grenache", "valpolicella", "nebbiolo",
        "zweigelt", "dunaj", "lanessan", "bordeaux", "chateau", "ch.",
        "amarone", "sangiovese", "cannonau", "montalcino",
        "barbaresco", "etna rosso", "priorat", "camins del priorat",
        "beaumont", "giscours", "pontet", "pavillon rouge", "sassicaia",
        "tignanello", "biserno", "il pino", "petalos", "skale",
        "house red wine", "rouci", "springer", "sedlak", "riscal",
        "muga", "altare", "vietti", "vajra", "red wine", "cervene vino",
        "valdemoreda", "brunello", "medoc", "saint emillion", "st emillion"
    ]):
        return "vino_cervene"

    # obecná vína, pokud se nechytla výše
    if contains_any(item, [
        "vino", "vina", "wine", "sklenicka vina", "sklenka vina",
        "lahev vina", "wd revine", "revine", "0,1 ", "0,15 ",
        "0,05 ", "0,7 ", "0,75", "1,5"
    ]):
        return "vino_ostatni"

    # ------------------------------------------------------------
    # Koktejly
    # ------------------------------------------------------------
    if contains_any(item, [
        "cocktail", "coctail", "aperol", "spritz", "negroni",
        "martini", "margarita", "mojito", "gin tonic", "gin-tonic",
        "gintonic", "old fashioned", "manhattan", "sour", "daiquiri",
        "paloma", "mule", "dark & stormy", "dark&stormy", "stormy",
        "gimlet", "cosmopolitan", "espresso martini", "cuba libre",
        "pina colada", "hugo", "kir royal", "bellini", "tiny",
        "highball", "penicillin", "bloody", "skinny", "cucumber smash",
        "maple old fashioned", "rhubarb negroni", "basil margarita",
        "seven giants paloma", "mlýnec 75", "mlynec 75", "bohemian 75"
    ]):
        return "koktejl"

    # ------------------------------------------------------------
    # Destiláty / likéry
    # ------------------------------------------------------------
    if contains_any(item, [
        "rum", "zacapa", "diplomatico", "plantation", "pyrat", "santos",
        "havana", "ron roble", "blue mauritius", "zaya", "whisky",
        "whiskey", "jack", "jameson", "chivas", "talisker", "macallan",
        "lagavulin", "laphroaig", "glenlivet", "glenmorangie", "nikka",
        "hibiki", "goldcock", "balvenie", "ardbeg", "vodka", "grey goose",
        "beluga", "absolut", "ketel", "gin", "hendrick", "hendricks",
        "monkey", "tanqueray", "bombay", "beefeater", "botanist",
        "tequila", "don julio", "olmeca", "patron", "teremana",
        "cognac", "hennessy", "remy", "martel", "martell", "delamain",
        "godet", "courvoisier", "armagnac", "grappa", "slivovice",
        "hruskovice", "merunkovice", "becherovka", "fernet", "jager",
        "baileys", "amaretto", "limoncello", "cointreau", "grand marnier",
        "campari", "sambuca", "frangelico", "averna", "metaxa", "calvados",
        "port", "porto", "sherry", "maury", "kahlua", "absinth",
        "bourbon", "bulleit", "four roses", "makers mark", "sailor jerry",
        "digestive"
    ]):
        return "destilat_liker"

    # ------------------------------------------------------------
    # Dezerty
    # ------------------------------------------------------------
    if contains_any(item, [
        "dezert", "dessert", "petit fours", "fondant", "cokolad",
        "ganache", "creme brule", "creme brulee", "créme", "brule",
        "vetrnik", "kolac", "dort", "cheesecake", "sorbet", "zmrzlina",
        "pavlova", "rakvicka", "laskonka", "makovec", "pernik",
        "profiterol", "tiramisu", "mille feuille", "strudl",
        "jablecny zavin", "tarte tatin", "panna cotta", "pistaciovy krem",
        "yuzu", "opaly", "valrhona", "pred-dezert", "pred dezert",
        "kremrole", "linecke", "brownie", "espuma", "semifredo",
        "tonka", "mango creme", "cremeux", "slany karamel",
        "arasidovy", "malinovy", "sezamovy", "puding", "rumbaba",
        "apple pie", "vanilkova", "kokosova", "marinovane jahody",
        "rebarbora", "svestka", "ananas", "merunky", "visen"
    ]):
        return "dezert"

    # ------------------------------------------------------------
    # Dětské položky
    # ------------------------------------------------------------
    if contains_any(item, [
        "detske", "detsky", "do 12 let", "do 6 let"
    ]):
        return "detske"

    # ------------------------------------------------------------
    # Předkrmy / polévky / tataráky
    # ------------------------------------------------------------
    if contains_any(item, [
        "tatarak", "tartar", "carpaccio", "ceviche", "crudo",
        "foie gras", "foie", "parfait", "pastika", "predkrm",
        "kroketa", "kanapky", "amouse", "amuse", "uzene",
        "uhor", "sneci", "salat", "burrata", "buratta",
        "kozi syr", "krasolesi", "vyber syru", "syr", "sashimi",
        "gravlax", "parfait"
    ]):
        return "predkrm"

    if contains_any(item, [
        "polevka", "kulajda", "kaldoun", "consomme", "krem",
        "veloute", "borsc", "gazpacho", "kapustnice", "vyvar",
        "ribollita", "vichyssoise"
    ]):
        return "polevka"

    # ------------------------------------------------------------
    # Hlavní jídla: ryby / mořské plody
    # ------------------------------------------------------------
    if contains_any(item, [
        "candat", "losos", "pstruh", "siven", "treska", "das",
        "morsky vlk", "morsky das", "kambala", "halibut", "smuha",
        "jeseter", "sumec", "makrela", "tunak", "prazma", "ryba",
        "fish", "krevety", "musle", "sv. jakuba", "jakuba",
        "langust", "raci", "rakem", "humr", "uhor", "oyster",
        "ustrice", "hamachi", "chobotnice", "kalamary", "chapadlo"
    ]):
        return "hlavni_ryba_morske_plody"

    # ------------------------------------------------------------
    # Hlavní jídla: maso
    # ------------------------------------------------------------
    if contains_any(item, [
        "teleci", "hovezi", "veprove", "vepr", "kachna", "kachni",
        "kure", "kureci", "kanci", "jeleni", "jehne", "srnci",
        "danci", "zebro", "brisket", "steak", "striploin",
        "rib eye", "ribeye", "wagyu", "rump", "tomahawk",
        "wellington", "rossini", "rizek", "pluma", "licko",
        "konfit", "husi", "husa", "presti", "svickova", "tataki",
        "kralik", "zajic", "danek", "husí", "farmarske", "farmarské",
        "shio koji", "krocan", "seleci", "bucek", "kotlety"
    ]):
        return "hlavni_maso"

    # ------------------------------------------------------------
    # Vegetariánské / přílohy / sacharidové hlavní
    # ------------------------------------------------------------
    if contains_any(item, [
        "veget", "veg", "vegetarianske", "vegan", "risotto", "rizoto",
        "raviola", "ravioli", "tajarin", "pasta", "gnocchi",
        "tortelloni", "pirohy", "spag", "spätzle", "specle",
        "brambory", "topinambur", "celer", "kvetak", "chrest",
        "dynove", "houby", "houbove", "repa", "koren", "mrkev",
        "salat panzanella", "smazene vejce", "vejce", "kroupy",
        "pohankove", "krupicove noky", "krupicova kase", "hranolky",
        "knedlik", "grilovana zelenina", "kapr puding", "okurka",
        "spenat", "zeli", "paprika", "cocka", "fazol", "cibule"
    ]):
        return "hlavni_veget_priloha"

    # ------------------------------------------------------------
    # Obecné jídlo, pokud se nechytlo výše
    # ------------------------------------------------------------
    if contains_any(item, [
        "hlavni", "jidlo", "special dne", "specialni hlavni",
        "special hlavni", "special predkrm", "specialni predkrm",
        "snack", "kanapky"
    ]):
        return "ostatni_jidlo"

    # ------------------------------------------------------------
    # Obecné nápoje, pokud se nechytly výše
    # ------------------------------------------------------------
    if contains_any(item, [
        "napoj", "ostatni napoje", "beverage", "drink"
    ]):
        return "ostatni_napoje"

    return "ostatni"


def prepare_reservations() -> pd.DataFrame:
    df = load_csv(RESERVATIONS_FILE)

    df["id_zakaznika"] = pd.to_numeric(
        df["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    df["datum"] = pd.to_datetime(
        df["datum"],
        errors="coerce"
    )

    df["osoby"] = pd.to_numeric(
        df["osoby"],
        errors="coerce"
    )

    # Čas rezervace převedeme na hodinu
    df["cas"] = df["cas"].astype("string").str.strip()

    df["cas_datetime"] = pd.to_datetime(
        df["cas"],
        format="%H:%M:%S",
        errors="coerce"
    )

    # Pokud je čas někde bez sekund, zkusíme formát HH:MM
    missing_time = df["cas_datetime"].isna()

    df.loc[missing_time, "cas_datetime"] = pd.to_datetime(
        df.loc[missing_time, "cas"],
        format="%H:%M",
        errors="coerce"
    )

    df["hodina_rezervace"] = df["cas_datetime"].dt.hour
    df["casovy_usek"] = df["hodina_rezervace"].apply(get_time_segment)

    df = df.dropna(subset=["id_zakaznika", "datum"])

    return df


def create_reservation_features(reservations: pd.DataFrame) -> pd.DataFrame:
    history = reservations[reservations["datum"] <= CUTOFF_DATE].copy()

    reservation_features = history.groupby("id_zakaznika").agg(
        pocet_rezervaci=("datum", "count"),
        prvni_rezervace=("datum", "min"),
        posledni_rezervace=("datum", "max"),
        prumer_osob=("osoby", "mean"),
        max_osob=("osoby", "max"),
        oblibena_restaurace=("restaurace", most_common_value),
        je_v_klubu=("je_v_klubu", most_common_value),
        segment=("segment_final", most_common_value),

        # Časové features
        prumerna_hodina_rezervace=("hodina_rezervace", "mean"),
        std_hodina_rezervace=("hodina_rezervace", "std"),
        oblibeny_casovy_usek=("casovy_usek", most_common_value),
        pocet_casovych_useku=("casovy_usek", "nunique"),
    ).reset_index()

    reservation_features["dny_od_posledni_rezervace"] = (
        CUTOFF_DATE - reservation_features["posledni_rezervace"]
    ).dt.days

    reservation_features["delka_vztahu_dny"] = (
        reservation_features["posledni_rezervace"] - reservation_features["prvni_rezervace"]
    ).dt.days

    # Pokud má zákazník jen jednu rezervaci, std je NaN.
    # V takovém případě bereme variabilitu času jako 0.
    reservation_features["std_hodina_rezervace"] = (
        reservation_features["std_hodina_rezervace"].fillna(0)
    )

    # Počet rezervací za posledních X dní před cutoff date
    for days in [30, 90, 180, 365]:
        col_name = f"pocet_rezervaci_{days}d"

        start_date = CUTOFF_DATE - pd.Timedelta(days=days)

        tmp = (
            history[history["datum"] >= start_date]
            .groupby("id_zakaznika")
            .size()
            .reset_index(name=col_name)
        )

        reservation_features = reservation_features.merge(
            tmp,
            on="id_zakaznika",
            how="left"
        )

        reservation_features[col_name] = (
            reservation_features[col_name]
            .fillna(0)
            .astype(int)
        )

    # Podíly jednotlivých časových úseků
    if "casovy_usek" in history.columns and history["casovy_usek"].notna().sum() > 0:
        time_pivot = pd.crosstab(
            history["id_zakaznika"],
            history["casovy_usek"],
            normalize="index"
        ).reset_index()

        time_pivot.columns = [
            "id_zakaznika" if col == "id_zakaznika" else f"podil_{col}"
            for col in time_pivot.columns
        ]

        reservation_features = reservation_features.merge(
            time_pivot,
            on="id_zakaznika",
            how="left"
        )

    # Zajistíme, že všechny očekávané časové podíly existují
    expected_time_share_columns = [
        "podil_rano",
        "podil_obed",
        "podil_odpoledne",
        "podil_vecere",
        "podil_pozdni_vecer",
        "podil_noc",
    ]

    for col in expected_time_share_columns:
        if col not in reservation_features.columns:
            reservation_features[col] = 0

        reservation_features[col] = reservation_features[col].fillna(0)

    # Podíl nejoblíbenějšího časového úseku
    reservation_features["podil_oblibeneho_casoveho_useku"] = (
        reservation_features[expected_time_share_columns].max(axis=1)
    )

    return reservation_features


def create_target(reservations: pd.DataFrame) -> pd.DataFrame:
    target_end = CUTOFF_DATE + pd.Timedelta(days=PREDICTION_WINDOW_DAYS)

    future = reservations[
        (reservations["datum"] > CUTOFF_DATE)
        & (reservations["datum"] <= target_end)
    ].copy()

    target = (
        future.groupby("id_zakaznika")
        .size()
        .reset_index(name="pocet_budoucich_rezervaci")
    )

    target["vratil_se"] = 1

    return target[["id_zakaznika", "vratil_se", "pocet_budoucich_rezervaci"]]


def create_orders_features() -> pd.DataFrame:
    orders = safe_load_csv(ORDERS_FILE)

    if orders.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    orders["id_zakaznika"] = pd.to_numeric(
        orders["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    orders["datum"] = pd.to_datetime(
        orders["datum"],
        errors="coerce"
    )

    orders["utrata"] = pd.to_numeric(
        orders["utrata"],
        errors="coerce"
    )

    orders["NumberOfCovers"] = pd.to_numeric(
        orders["NumberOfCovers"],
        errors="coerce"
    )

    orders["polozka"] = orders["polozka"].astype("string").str.strip()
    orders["kategorie_polozky"] = orders["polozka"].apply(categorize_order_item)

    orders = orders.dropna(subset=["id_zakaznika"])
    orders = orders[orders["datum"] <= CUTOFF_DATE].copy()

    if orders.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    print()
    print("Kategorie objednávek podle počtu položek:")
    print(orders["kategorie_polozky"].value_counts(dropna=False).head(60))

    # ------------------------------------------------------------
    # Agregace na úroveň účtu
    # ------------------------------------------------------------
    account_features = orders.groupby(["id_zakaznika", "ucet"]).agg(
        datum_uctu=("datum", "min"),
        utrata_ucet=("utrata", "sum"),
        pocet_polozek_ucet=("polozka", "count"),
        pocet_kategorii_ucet=("kategorie_polozky", "nunique"),
        osoby_ucet=("NumberOfCovers", "max"),
        obed_vecere_ucet=("obed_vecere", most_common_value),
        jazyk_ucet=("jazyk", most_common_value),
    ).reset_index()

    account_features["utrata_na_osobu_ucet"] = (
        account_features["utrata_ucet"] / account_features["osoby_ucet"].replace(0, np.nan)
    )

    account_features["utrata_na_osobu_ucet"] = (
        account_features["utrata_na_osobu_ucet"].replace([np.inf, -np.inf], np.nan)
    )

    order_features = account_features.groupby("id_zakaznika").agg(
        pocet_uctu=("ucet", "nunique"),
        celkova_utrata=("utrata_ucet", "sum"),
        prumerna_utrata_na_ucet=("utrata_ucet", "mean"),
        median_utrata_na_ucet=("utrata_ucet", "median"),
        max_utrata_na_ucet=("utrata_ucet", "max"),
        prumer_polozek_na_ucet=("pocet_polozek_ucet", "mean"),
        median_polozek_na_ucet=("pocet_polozek_ucet", "median"),
        prumer_kategorii_na_ucet=("pocet_kategorii_ucet", "mean"),
        prumerna_utrata_na_osobu=("utrata_na_osobu_ucet", "mean"),
        oblibeny_jazyk=("jazyk_ucet", most_common_value),
        oblibeny_typ_navstevy=("obed_vecere_ucet", most_common_value),
    ).reset_index()

    # ------------------------------------------------------------
    # Item-level metriky
    # ------------------------------------------------------------
    item_features = orders.groupby("id_zakaznika").agg(
        pocet_objednanych_polozek=("polozka", "count"),
        prumerna_utrata_polozka=("utrata", "mean"),
        median_utrata_polozka=("utrata", "median"),
        pocet_kategorii_polozek=("kategorie_polozky", "nunique"),
        nejcastejsi_kategorie_polozky=("kategorie_polozky", most_common_value),
    ).reset_index()

    order_features = order_features.merge(
        item_features,
        on="id_zakaznika",
        how="left"
    )

    # ------------------------------------------------------------
    # Podíly kategorií podle počtu položek
    # ------------------------------------------------------------
    category_pivot = pd.crosstab(
        orders["id_zakaznika"],
        orders["kategorie_polozky"],
        normalize="index"
    ).reset_index()

    category_pivot.columns = [
        "id_zakaznika" if col == "id_zakaznika" else f"podil_obj_{col}"
        for col in category_pivot.columns
    ]

    order_features = order_features.merge(
        category_pivot,
        on="id_zakaznika",
        how="left"
    )

    # ------------------------------------------------------------
    # Podíly kategorií podle útraty
    # ------------------------------------------------------------
    spend_by_category = (
        orders
        .groupby(["id_zakaznika", "kategorie_polozky"])["utrata"]
        .sum()
        .reset_index()
    )

    total_spend = (
        orders
        .groupby("id_zakaznika")["utrata"]
        .sum()
        .reset_index(name="total_spend_for_share")
    )

    spend_by_category = spend_by_category.merge(
        total_spend,
        on="id_zakaznika",
        how="left"
    )

    spend_by_category["podil_utrata"] = (
        spend_by_category["utrata"] / spend_by_category["total_spend_for_share"].replace(0, np.nan)
    )

    spend_by_category["podil_utrata"] = (
        spend_by_category["podil_utrata"].replace([np.inf, -np.inf], np.nan)
    )

    spend_pivot = spend_by_category.pivot_table(
        index="id_zakaznika",
        columns="kategorie_polozky",
        values="podil_utrata",
        fill_value=0
    ).reset_index()

    spend_pivot.columns = [
        "id_zakaznika" if col == "id_zakaznika" else f"podil_utrata_{col}"
        for col in spend_pivot.columns
    ]

    order_features = order_features.merge(
        spend_pivot,
        on="id_zakaznika",
        how="left"
    )

    expected_categories = [
        "servis_voucher_doplatek",
        "brunch",
        "brunch_napoje",
        "lunch_obed",
        "degustacni_menu",
        "vinne_parovani",
        "napojovy_balicek",
        "festival_menu",
        "menu_obecne",
        "voda",
        "kava",
        "caj",
        "nealko",
        "juice",
        "pivo",
        "vino_sumive",
        "vino_rose_oranzove",
        "vino_bile",
        "vino_cervene",
        "vino_ostatni",
        "koktejl",
        "destilat_liker",
        "dezert",
        "detske",
        "predkrm",
        "polevka",
        "hlavni_ryba_morske_plody",
        "hlavni_maso",
        "hlavni_veget_priloha",
        "ostatni_jidlo",
        "ostatni_napoje",
        "nezname",
        "ostatni",
    ]

    for category in expected_categories:
        count_share_col = f"podil_obj_{category}"
        spend_share_col = f"podil_utrata_{category}"

        if count_share_col not in order_features.columns:
            order_features[count_share_col] = 0

        if spend_share_col not in order_features.columns:
            order_features[spend_share_col] = 0

        order_features[count_share_col] = order_features[count_share_col].fillna(0)
        order_features[spend_share_col] = order_features[spend_share_col].fillna(0)

    return order_features


def create_mailkit_features() -> pd.DataFrame:
    mailkit = safe_load_csv(MAILKIT_FILE)

    if mailkit.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    mailkit["id_zakaznika"] = pd.to_numeric(
        mailkit["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    mailkit["message_date"] = pd.to_datetime(
        mailkit["message_date"],
        errors="coerce"
    )

    mailkit = mailkit.dropna(subset=["id_zakaznika"])
    mailkit = mailkit[mailkit["message_date"] <= CUTOFF_DATE].copy()

    if mailkit.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    features = mailkit.groupby("id_zakaznika").agg(
        pocet_emailu=("ID_email", "count"),
        pocet_kampani=("ID_send", "nunique"),
        posledni_email=("message_date", "max"),
    ).reset_index()

    features["dny_od_posledniho_emailu"] = (
        CUTOFF_DATE - features["posledni_email"]
    ).dt.days

    return features


def create_mailkit_response_features() -> pd.DataFrame:
    responses = safe_load_csv(MAILKIT_RESPONSES_FILE)

    if responses.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    responses["id_zakaznika"] = pd.to_numeric(
        responses["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    responses["date"] = pd.to_datetime(
        responses["date"],
        errors="coerce"
    )

    responses = responses.dropna(subset=["id_zakaznika"])
    responses = responses[responses["date"] <= CUTOFF_DATE].copy()

    if responses.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    features = responses.groupby("id_zakaznika").agg(
        pocet_email_reakci=("type", "count"),
        pocet_typu_reakci=("type", "nunique"),
        posledni_email_reakce=("date", "max"),
    ).reset_index()

    if "type" in responses.columns:
        pivot = pd.crosstab(
            responses["id_zakaznika"],
            responses["type"]
        ).reset_index()

        pivot.columns = [
            "id_zakaznika" if col == "id_zakaznika" else f"email_response_{col}"
            for col in pivot.columns
        ]

        features = features.merge(
            pivot,
            on="id_zakaznika",
            how="left"
        )

    features["dny_od_posledni_email_reakce"] = (
        CUTOFF_DATE - features["posledni_email_reakce"]
    ).dt.days

    return features


def create_bounce_features() -> pd.DataFrame:
    bounces = safe_load_csv(MAILKIT_BOUNCE_FILE)

    if bounces.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    bounces["id_zakaznika"] = pd.to_numeric(
        bounces["id_zakaznika"],
        errors="coerce"
    ).astype("Int64")

    bounces = bounces.dropna(subset=["id_zakaznika"])

    if bounces.empty:
        return pd.DataFrame(columns=["id_zakaznika"])

    features = bounces.groupby("id_zakaznika").agg(
        pocet_bounce=("ID_EMAIL", "count"),
        pocet_bounce_kategorii=("BOUNCE_CAT", "nunique"),
        nejcastejsi_bounce=("BOUNCE_CAT", most_common_value),
    ).reset_index()

    return features


def main() -> None:
    print("Načítám rezervace...")
    reservations = prepare_reservations()

    print(f"Cutoff date: {CUTOFF_DATE.date()}")
    print(f"Prediction window: {PREDICTION_WINDOW_DAYS} dní")
    print(f"Počet rezervací celkem: {len(reservations)}")

    print()
    print("Počet rezervací podle časového úseku:")
    if "casovy_usek" in reservations.columns:
        print(reservations["casovy_usek"].value_counts(dropna=False))

    customer_dataset = create_reservation_features(reservations)

    target = create_target(reservations)

    customer_dataset = customer_dataset.merge(
        target,
        on="id_zakaznika",
        how="left"
    )

    customer_dataset["vratil_se"] = (
        customer_dataset["vratil_se"]
        .fillna(0)
        .astype(int)
    )

    customer_dataset["pocet_budoucich_rezervaci"] = (
        customer_dataset["pocet_budoucich_rezervaci"]
        .fillna(0)
        .astype(int)
    )

    print("Přidávám objednávkové features...")
    order_features = create_orders_features()
    customer_dataset = customer_dataset.merge(
        order_features,
        on="id_zakaznika",
        how="left"
    )

    print("Přidávám Mailkit features...")
    mailkit_features = create_mailkit_features()
    customer_dataset = customer_dataset.merge(
        mailkit_features,
        on="id_zakaznika",
        how="left"
    )

    print("Přidávám Mailkit response features...")
    response_features = create_mailkit_response_features()
    customer_dataset = customer_dataset.merge(
        response_features,
        on="id_zakaznika",
        how="left"
    )

    print("Přidávám bounce features...")
    bounce_features = create_bounce_features()
    customer_dataset = customer_dataset.merge(
        bounce_features,
        on="id_zakaznika",
        how="left"
    )

    # Fill hodnoty pro počty, podíly a objednávkové numerické features
    count_like_columns = [
        col for col in customer_dataset.columns
        if col.startswith("pocet_")
        or col.startswith("email_response_")
        or col.startswith("podil_")
        or col in [
            "celkova_utrata",
            "podil_oblibeneho_casoveho_useku",
            "std_hodina_rezervace",
            "prumerna_utrata_na_ucet",
            "median_utrata_na_ucet",
            "max_utrata_na_ucet",
            "prumer_polozek_na_ucet",
            "median_polozek_na_ucet",
            "prumer_kategorii_na_ucet",
            "prumerna_utrata_na_osobu",
            "prumerna_utrata_polozka",
            "median_utrata_polozka",
        ]
    ]

    for col in count_like_columns:
        customer_dataset[col] = customer_dataset[col].fillna(0)

    # Datumové sloupce pro model nepotřebujeme ve finálním tréninku,
    # ale necháme je v datasetu pro kontrolu.
    customer_dataset = customer_dataset.sort_values(
        by=["posledni_rezervace", "id_zakaznika"],
        ascending=True
    ).reset_index(drop=True)

    output_path = PROCESSED_DIR / OUTPUT_FILE

    customer_dataset.to_csv(
        output_path,
        index=False,
        sep=";",
        encoding="utf-8-sig"
    )

    print()
    print("Hotovo.")
    print(f"Dataset uložen do: {output_path}")
    print(f"Počet zákazníků: {len(customer_dataset)}")

    print()
    print("Target distribuce:")
    print(customer_dataset["vratil_se"].value_counts(dropna=False))

    print()
    print("Target distribuce v procentech:")
    print(customer_dataset["vratil_se"].value_counts(normalize=True, dropna=False))

    print()
    print("Nové časové sloupce:")
    time_columns = [
        col for col in customer_dataset.columns
        if "casovy" in col
        or "hodina" in col
        or col.startswith("podil_rano")
        or col.startswith("podil_obed")
        or col.startswith("podil_odpoledne")
        or col.startswith("podil_vecere")
        or col.startswith("podil_pozdni_vecer")
        or col.startswith("podil_noc")
    ]
    print(time_columns)

    print()
    print("Nové objednávkové sloupce:")
    order_columns = [
        col for col in customer_dataset.columns
        if col.startswith("podil_obj_")
        or col.startswith("podil_utrata_")
        or col in [
            "prumerna_utrata_na_ucet",
            "median_utrata_na_ucet",
            "max_utrata_na_ucet",
            "prumer_polozek_na_ucet",
            "median_polozek_na_ucet",
            "prumer_kategorii_na_ucet",
            "prumerna_utrata_na_osobu",
            "pocet_kategorii_polozek",
            "nejcastejsi_kategorie_polozky",
        ]
    ]
    print(order_columns)

    print()
    print("Distribuce oblíbeného časového úseku:")
    if "oblibeny_casovy_usek" in customer_dataset.columns:
        print(customer_dataset["oblibeny_casovy_usek"].value_counts(dropna=False))

    print()
    print("Top nejčastější kategorie položek u zákazníků:")
    if "nejcastejsi_kategorie_polozky" in customer_dataset.columns:
        print(customer_dataset["nejcastejsi_kategorie_polozky"].value_counts(dropna=False).head(30))

    print()
    print("Náhled:")
    print(customer_dataset.head(10))


if __name__ == "__main__":
    main()
