from pathlib import Path
from datetime import datetime
import sys

import pandas as pd
import streamlit as st


PROJECT_DIR = Path(__file__).resolve().parents[1]
APP_DIR = Path(__file__).resolve().parent
UI_IMPORT_DIR = PROJECT_DIR / "data" / "imports" / "ui_uploads"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from data_access import DATABASE_PATH, load_customer_marketing_data


st.set_page_config(
    page_title="Customer Churn & Campaign Dashboard",
    layout="wide",
)


NUMERIC_COLUMNS = [
    "churn_risk",
    "pravdepodobnost_navratu",
    "dny_od_posledni_rezervace",
    "pocet_rezervaci",
    "pocet_rezervaci_90d",
    "pocet_uctu",
    "pocet_uctu_90d",
    "celkova_utrata",
    "prumerna_utrata_na_ucet",
    "prumerna_utrata_na_osobu",
    "pocet_objednanych_polozek",
    "pocet_emailu",
    "pocet_kampani",
    "pocet_email_reakci",
    "pocet_email_read",
    "pocet_email_click",
    "pocet_email_unsubscribe",
    "pocet_email_spam_report",
    "pocet_bounce",
    "pocet_budoucich_rezervaci",
    "pocet_rezervaci_po_poslednim_emailu",
    "pocet_navstev_po_poslednim_emailu",
    "email_response_rate",
    "email_click_rate",
    "email_bounce_rate",
]


DATE_COLUMNS = [
    "posledni_rezervace",
    "prvni_objednavka",
    "posledni_objednavka",
    "posledni_email",
    "posledni_email_reakce",
    "feature_date",
]


@st.cache_data
def load_data() -> tuple[pd.DataFrame, str]:
    df, source = load_customer_marketing_data()
    return prepare_dataframe(df), source


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for column in NUMERIC_COLUMNS:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    for column in DATE_COLUMNS:
        if column in df.columns:
            df[column] = pd.to_datetime(df[column], errors="coerce")

    if "is_local_prospect" in df.columns:
        df["is_local_prospect"] = df["is_local_prospect"].fillna(False).astype(bool)
    if "email_marketing_allowed" in df.columns:
        df["email_marketing_allowed"] = df["email_marketing_allowed"].fillna(True).astype(bool)

    return df


def format_percent(value) -> str:
    if pd.isna(value):
        return "-"
    return f"{value * 100:.1f} %"


def format_number(value) -> str:
    if pd.isna(value):
        return "-"
    return f"{value:,.0f}".replace(",", " ")


def format_money(value) -> str:
    if pd.isna(value):
        return "-"
    return f"{value:,.0f} Kč".replace(",", " ")


def get_csv_download(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")


def safe_filename(name: str) -> str:
    allowed = []
    for char in name:
        if char.isalnum() or char in {".", "-", "_"}:
            allowed.append(char)
        else:
            allowed.append("_")
    return "".join(allowed)


def get_database_status() -> dict:
    from src.database.connection import connect

    with connect() as connection:
        counts = {}
        for table in [
            "stg_reservations",
            "stg_orders",
            "stg_mailkit_sends",
            "stg_mailkit_responses",
            "stg_mailkit_bounces",
            "stg_campaign_details",
            "core_customers",
            "features_customer_current",
            "ml_customer_churn_scores",
            "mart_customer_marketing",
        ]:
            counts[table] = connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

        dates = connection.execute(
            """
            SELECT
                (SELECT max(reservation_date) FROM core_reservations) AS posledni_rezervace,
                (SELECT max(order_date) FROM core_orders) AS posledni_objednavka,
                (SELECT cast(max(message_date) AS DATE) FROM core_email_sends) AS posledni_email,
                (SELECT max(feature_date) FROM features_customer_current) AS feature_date,
                (SELECT max(score_date) FROM ml_customer_churn_scores) AS score_date
            """
        ).fetchone()

        last_imports = connection.execute(
            """
            SELECT
                created_at,
                source_system,
                status,
                raw_row_count,
                accepted_row_count,
                duplicate_row_count,
                warning_count,
                error_count
            FROM import_batches
            ORDER BY created_at DESC
            LIMIT 10
            """
        ).fetchdf()

    return {
        "counts": counts,
        "dates": {
            "posledni_rezervace": dates[0],
            "posledni_objednavka": dates[1],
            "posledni_email": dates[2],
            "feature_date": dates[3],
            "score_date": dates[4],
        },
        "last_imports": last_imports,
    }


def save_uploaded_files(uploaded_files) -> list[Path]:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target_dir = UI_IMPORT_DIR / timestamp
    target_dir.mkdir(parents=True, exist_ok=True)

    paths = []
    for uploaded_file in uploaded_files:
        path = target_dir / safe_filename(uploaded_file.name)
        path.write_bytes(uploaded_file.getbuffer())
        paths.append(path)

    return paths


def available_values(df: pd.DataFrame, column: str) -> list:
    if column not in df.columns:
        return []
    return sorted(df[column].dropna().unique().tolist())


def filter_multiselect(df: pd.DataFrame, column: str, label: str, reset_token: int):
    values = available_values(df, column)
    if not values:
        return []
    return st.sidebar.multiselect(
        label,
        options=values,
        default=[],
        key=f"filter_{column}_{reset_token}",
    )


def apply_range_filter(
    filtered: pd.DataFrame,
    source: pd.DataFrame,
    column: str,
    label: str,
    step: float | int,
    reset_token: int,
    value_format: str | None = None,
):
    if column not in filtered.columns or column not in source.columns or source[column].dropna().empty:
        return filtered

    min_value = float(source[column].min())
    max_value = float(source[column].max())

    if min_value == max_value:
        return filtered

    min_key = f"filter_{column}_min_{reset_token}"
    max_key = f"filter_{column}_max_{reset_token}"
    slider_key = f"filter_{column}_slider_{reset_token}"

    def normalize_input_values() -> tuple[float, float]:
        selected_min = float(st.session_state.get(min_key, min_value))
        selected_max = float(st.session_state.get(max_key, max_value))
        selected_min = max(min_value, min(selected_min, max_value))
        selected_max = max(min_value, min(selected_max, max_value))
        if selected_min > selected_max:
            selected_min, selected_max = selected_max, selected_min
        st.session_state[min_key] = selected_min
        st.session_state[max_key] = selected_max
        return selected_min, selected_max

    if min_key not in st.session_state:
        st.session_state[min_key] = min_value
    if max_key not in st.session_state:
        st.session_state[max_key] = max_value

    selected_min, selected_max = normalize_input_values()
    slider_value = st.session_state.get(slider_key, (selected_min, selected_max))

    def sync_slider_to_inputs() -> None:
        selected_min, selected_max = st.session_state[slider_key]
        st.session_state[min_key] = float(selected_min)
        st.session_state[max_key] = float(selected_max)

    def sync_inputs_to_slider() -> None:
        selected_min, selected_max = normalize_input_values()
        st.session_state[slider_key] = (selected_min, selected_max)

    st.sidebar.markdown(
        f"<div style='margin-top: 45px; margin-bottom: -16px; color: #332f2c;'><strong>{label}</strong></div>",
        unsafe_allow_html=True
    )

    st.sidebar.markdown(
        "<style>div[data-testid='stSlider'] {margin-bottom: -20px;}</style>",
        unsafe_allow_html=True
    )


    st.sidebar.slider(
        " ",
        min_value=min_value,
        max_value=max_value,
        value=slider_value,
        step=float(step),
        format=value_format,
        key=slider_key,
        on_change=sync_slider_to_inputs,
    )

    left, right = st.sidebar.columns(2)
    with left:
        st.number_input(
            "Od",
            min_value=min_value,
            max_value=max_value,
            value=float(st.session_state[min_key]),
            step=float(step),
            key=min_key,
            on_change=sync_inputs_to_slider,
        )
    with right:
        st.number_input(
            "Do",
            min_value=min_value,
            max_value=max_value,
            value=float(st.session_state[max_key]),
            step=float(step),
            key=max_key,
            on_change=sync_inputs_to_slider,
        )

    selected_min = float(st.session_state[min_key])
    selected_max = float(st.session_state[max_key])

    if selected_min > selected_max:
        selected_min, selected_max = selected_max, selected_min

    if selected_min <= min_value and selected_max >= max_value:
        return filtered

    return filtered[
        (filtered[column] >= selected_min)
        & (filtered[column] <= selected_max)
    ]


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    filtered = df.copy()

    st.sidebar.header("Filtry")
    reset_token = int(st.session_state.get("filter_reset_token", 0))

    if st.sidebar.button("Resetovat filtry"):
        st.session_state["filter_reset_token"] = reset_token + 1
        st.rerun()

    filter_map = {
        "churn_segment": filter_multiselect(df, "churn_segment", "Churn segment", reset_token),
        "priorita_kontaktu": filter_multiselect(df, "priorita_kontaktu", "Priorita kontaktu", reset_token),
        "je_v_klubu": filter_multiselect(df, "je_v_klubu", "Je v klubu", reset_token),
        "customer_segment_type": filter_multiselect(df, "customer_segment_type", "Typ zákazníka", reset_token),
        "oblibena_restaurace": filter_multiselect(df, "oblibena_restaurace", "Oblíbená restaurace", reset_token),
        "kampanovy_segment": filter_multiselect(df, "kampanovy_segment", "Kampaňový segment", reset_token),
        "tema_kampane": filter_multiselect(df, "tema_kampane", "Téma kampaně", reset_token),
        "nejcastejsi_kategorie_polozky": filter_multiselect(df, "nejcastejsi_kategorie_polozky", "Top objednávková kategorie", reset_token),
    }

    for column, selected_values in filter_map.items():
        if selected_values and column in filtered.columns:
            filtered = filtered[filtered[column].isin(selected_values)]

    filtered = apply_range_filter(filtered, df, "churn_risk", "Churn risk", 0.01, reset_token)
    filtered = apply_range_filter(filtered, df, "dny_od_posledni_rezervace", "Dny od poslední rezervace", 10.0, reset_token, "%.0f")
    filtered = apply_range_filter(filtered, df, "pocet_rezervaci", "Počet rezervací", 1.0, reset_token, "%.0f")
    filtered = apply_range_filter(filtered, df, "celkova_utrata", "Celková útrata", 1000, reset_token, "%.0f Kč")
    filtered = apply_range_filter(filtered, df, "email_click_rate", "Email click rate", 0.01, reset_token)

    text_search = st.sidebar.text_input(
        "Vyhledat ID zákazníka",
        value="",
        key=f"filter_customer_search_{reset_token}",
    )
    if text_search.strip() and "id_zakaznika" in filtered.columns:
        filtered = filtered[
            filtered["id_zakaznika"].astype(str).str.contains(
                text_search.strip(),
                case=False,
                na=False,
            )
        ]

    return filtered


def value_counts_table(df: pd.DataFrame, column: str, label: str, limit: int | None = None) -> None:
    st.subheader(label)
    if column not in df.columns or df.empty:
        st.info("Bez dat.")
        return

    table = (
        df[column]
        .value_counts(dropna=False)
        .reset_index()
        .rename(columns={column: label, "count": "počet"})
    )
    if limit:
        table = table.head(limit)

    st.dataframe(table, width="stretch", hide_index=True)


def key_value_table(values: dict, first_column: str = "Ukazatel") -> pd.DataFrame:
    table = pd.DataFrame(values.items(), columns=[first_column, "Hodnota"])
    table["Hodnota"] = table["Hodnota"].astype("string")
    return table


def show_kpis(filtered: pd.DataFrame) -> None:
    total_customers = len(filtered)
    high_risk_count = filtered["churn_segment"].eq("vysoké riziko").sum() if "churn_segment" in filtered.columns else 0
    club_count = filtered["je_v_klubu"].eq("ano").sum() if "je_v_klubu" in filtered.columns else 0
    avg_churn_risk = filtered["churn_risk"].mean() if "churn_risk" in filtered.columns and not filtered.empty else pd.NA
    total_spend = filtered["celkova_utrata"].sum() if "celkova_utrata" in filtered.columns else 0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Zákazníků", format_number(total_customers))
    c2.metric("Vysoké riziko", format_number(high_risk_count))
    c3.metric("Klub", format_number(club_count))
    c4.metric("Průměrný churn", format_percent(avg_churn_risk))
    c5.metric("Útrata", format_money(total_spend))


def show_overview(filtered: pd.DataFrame) -> None:
    c1, c2, c3 = st.columns(3)
    with c1:
        value_counts_table(filtered, "churn_segment", "Riziko")
    with c2:
        value_counts_table(filtered, "priorita_kontaktu", "Priorita")
    with c3:
        value_counts_table(filtered, "customer_segment_type", "Typ zákazníka")

    st.divider()
    c4, c5 = st.columns(2)
    with c4:
        chart_data = (
            filtered.groupby("churn_segment", dropna=False)["celkova_utrata"]
            .sum()
            .reset_index()
            .rename(columns={"celkova_utrata": "utrata"})
        )
        st.subheader("Útrata podle rizika")
        st.bar_chart(chart_data, x="churn_segment", y="utrata")
    with c5:
        chart_data = (
            filtered.groupby("oblibena_restaurace", dropna=False)["id_zakaznika"]
            .count()
            .reset_index()
            .rename(columns={"id_zakaznika": "pocet"})
        )
        st.subheader("Zákazníci podle restaurace")
        st.bar_chart(chart_data, x="oblibena_restaurace", y="pocet")


def apply_analysis_time_filter(filtered: pd.DataFrame) -> pd.DataFrame:
    date_column = "posledni_email"
    if date_column not in filtered.columns or not filtered[date_column].notna().any():
        return filtered

    st.subheader("Časový filtr kampaní")
    c1, c2 = st.columns([1, 1.6])

    date_series = filtered[date_column].dropna()
    min_date = date_series.min().date()
    max_date = date_series.max().date()

    preset_options = [
        "Celé období",
        "Posledních 30 dní",
        "Posledních 90 dní",
        "Posledních 180 dní",
        "Posledních 365 dní",
        "Vlastní rozsah",
    ]
    with c1:
        preset = st.selectbox("Období", options=preset_options, key="analysis_time_preset")

    if preset == "Vlastní rozsah":
        default_range = (min_date, max_date)
    elif preset == "Celé období":
        default_range = (min_date, max_date)
    else:
        days = int(preset.split()[1])
        default_range = (max(min_date, (pd.Timestamp(max_date) - pd.Timedelta(days=days)).date()), max_date)

    with c2:
        selected_range = st.date_input(
            "Rozsah posledního emailu",
            value=default_range,
            min_value=min_date,
            max_value=max_date,
            key=f"analysis_time_range_email_{preset}",
        )

    if not isinstance(selected_range, tuple) or len(selected_range) != 2:
        return filtered

    start_date, end_date = selected_range
    if start_date > end_date:
        start_date, end_date = end_date, start_date

    result = filtered[
        (filtered[date_column].dt.date >= start_date)
        & (filtered[date_column].dt.date <= end_date)
    ]
    st.caption(f"Analýza kampaní v období: {format_number(len(result))} zákazníků")
    return result


def apply_analysis_campaign_filter(filtered: pd.DataFrame) -> pd.DataFrame:
    campaign_options = {
        "Mailkit kampaň": "posledni_email_kampan",
        "Téma kampaně": "tema_kampane",
        "Kampaňový segment": "kampanovy_segment",
    }
    available_options = {
        label: column
        for label, column in campaign_options.items()
        if column in filtered.columns and filtered[column].dropna().any()
    }

    if not available_options:
        return filtered

    st.subheader("Filtr kampaně")
    c1, c2 = st.columns([1, 2])
    with c1:
        selected_label = st.selectbox(
            "Typ kampaně",
            options=list(available_options.keys()),
            key="analysis_campaign_column",
        )
    campaign_column = available_options[selected_label]
    values = sorted(filtered[campaign_column].dropna().astype(str).unique().tolist())

    with c2:
        selected_campaigns = st.multiselect(
            "Název kampaně",
            options=values,
            default=[],
            key=f"analysis_campaign_values_{campaign_column}",
        )

    if not selected_campaigns:
        st.caption("Filtr kampaně není aktivní.")
        return filtered

    result = filtered[filtered[campaign_column].astype(str).isin(selected_campaigns)]
    st.caption(f"Analýza po filtru kampaně: {format_number(len(result))} zákazníků")
    return result


def show_analysis(filtered: pd.DataFrame) -> None:
    st.subheader("Analýza zákazníků")

    if filtered.empty:
        st.info("Ve výběru není žádný zákazník.")
        return

    dashboard_df = apply_analysis_time_filter(filtered)
    dashboard_df = apply_analysis_campaign_filter(dashboard_df).copy()
    if dashboard_df.empty:
        st.info("Pro vybrané období nebo kampaně nejsou dostupná data.")
        return

    campaign_return_column = (
        "vratil_se_po_poslednim_emailu"
        if "vratil_se_po_poslednim_emailu" in dashboard_df.columns
        else "vratil_se"
    )

    if campaign_return_column in dashboard_df.columns:
        dashboard_df[campaign_return_column] = dashboard_df[campaign_return_column].fillna(False).astype(bool)
        dashboard_df["stav_navratu"] = dashboard_df[campaign_return_column].map({
            True: "Vrátil se",
            False: "Nevrátil se",
        })
    if "vratil_se" in dashboard_df.columns:
        dashboard_df["vratil_se"] = dashboard_df["vratil_se"].fillna(False).astype(bool)
        dashboard_df["stav_modeloveho_navratu"] = dashboard_df["vratil_se"].map({
            True: "Vrátil se",
            False: "Nevrátil se",
        })

    st.subheader("Dashboard")

    if campaign_return_column in dashboard_df.columns:
        returned_count = int(dashboard_df[campaign_return_column].sum())
        not_returned_count = int((~dashboard_df[campaign_return_column]).sum())
        return_rate = dashboard_df[campaign_return_column].mean()
    else:
        returned_count = 0
        not_returned_count = 0
        return_rate = pd.NA

    avg_customer_spend = (
        dashboard_df["celkova_utrata"].mean()
        if "celkova_utrata" in dashboard_df.columns and not dashboard_df.empty
        else pd.NA
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Vrátil se", format_number(returned_count))
    c2.metric("Nevrátil se", format_number(not_returned_count))
    c3.metric("Míra návratu", format_percent(return_rate))
    c4.metric("Email reakce", format_number(dashboard_df.get("pocet_email_reakci", pd.Series(dtype=float)).sum()))
    c5.metric("Průměrná útrata na zákazníka", format_money(avg_customer_spend))

    st.divider()
    st.subheader("Dopad emailů a validace modelu")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Vliv emailu na návrat zákazníků")
        if {campaign_return_column, "pocet_emailu"}.issubset(dashboard_df.columns):
            email_df = dashboard_df.copy()
            email_df["email_segment"] = "Bez emailu"
            email_df.loc[email_df["pocet_emailu"].fillna(0) > 0, "email_segment"] = "Email doručen"
            if "pocet_email_reakci" in email_df.columns:
                email_df.loc[email_df["pocet_email_reakci"].fillna(0) > 0, "email_segment"] = "Reakce na email"
            if "pocet_email_click" in email_df.columns:
                email_df.loc[email_df["pocet_email_click"].fillna(0) > 0, "email_segment"] = "Klik na email"
            if "pocet_bounce" in email_df.columns:
                email_df.loc[email_df["pocet_bounce"].fillna(0) > 0, "email_segment"] = "Bounce"

            email_chart = (
                email_df.groupby(["email_segment", "stav_navratu"], dropna=False)
                .size()
                .reset_index(name="pocet_zakazniku")
            )
            st.vega_lite_chart(
                email_chart,
                {
                    "mark": {"type": "bar", "tooltip": True},
                    "encoding": {
                        "x": {"field": "email_segment", "type": "nominal", "title": "Email segment"},
                        "y": {"field": "pocet_zakazniku", "type": "quantitative", "title": "Počet zákazníků"},
                        "color": {
                            "field": "stav_navratu",
                            "type": "nominal",
                            "title": "Stav",
                            "scale": {
                                "domain": ["Vrátil se", "Nevrátil se"],
                                "range": ["#2563eb", "#dc2626"],
                            },
                        },
                        "xOffset": {"field": "stav_navratu"},
                    },
                },
                width="stretch",
            )
        else:
            st.info("Pro graf chybí sloupce `vratil_se` nebo `pocet_emailu`.")

    with c2:
        st.subheader("Churn risk vs skutečný návrat")
        if {"churn_risk", "vratil_se"}.issubset(dashboard_df.columns):
            model_check_df = dashboard_df.dropna(subset=["churn_risk"]).copy()
            model_check_df["rizikove_pasmo"] = pd.cut(
                model_check_df["churn_risk"],
                bins=[0, 0.2, 0.4, 0.6, 0.8, 1],
                labels=["0-20 %", "21-40 %", "41-60 %", "61-80 %", "81-100 %"],
                include_lowest=True,
            )
            model_check_chart = (
                model_check_df.groupby(["rizikove_pasmo", "stav_modeloveho_navratu"], dropna=False)
                .size()
                .reset_index(name="pocet_zakazniku")
            )
            st.vega_lite_chart(
                model_check_chart,
                {
                    "mark": {"type": "bar", "tooltip": True},
                    "encoding": {
                        "x": {"field": "rizikove_pasmo", "type": "ordinal", "title": "Churn risk"},
                        "y": {"field": "pocet_zakazniku", "type": "quantitative", "title": "Počet zákazníků"},
                        "color": {
                            "field": "stav_modeloveho_navratu",
                            "type": "nominal",
                            "title": "Stav",
                            "scale": {
                                "domain": ["Vrátil se", "Nevrátil se"],
                                "range": ["#2563eb", "#dc2626"],
                            },
                        },
                    },
                },
                width="stretch",
            )
        else:
            st.info("Pro graf chybí sloupce `churn_risk` nebo `vratil_se`.")

    st.divider()
    st.subheader("Výkonnost kampaní")
    campaign_column = "posledni_email_kampan" if "posledni_email_kampan" in dashboard_df.columns else "tema_kampane"
    campaign_label = "Mailkit kampaň" if campaign_column == "posledni_email_kampan" else "Téma kampaně"

    c1 = st.container()
    with c1:
        st.subheader("Míra návratu podle kampaně")
        if {campaign_column, campaign_return_column}.issubset(dashboard_df.columns):
            campaign_df = dashboard_df.dropna(subset=[campaign_column]).copy()
            if not campaign_df.empty:
                overall_return_rate = campaign_df[campaign_return_column].mean()
                aggregations = {
                    "pocet_zakazniku": ("id_zakaznika", "count"),
                    "mira_navratu": (campaign_return_column, "mean"),
                }
                if "pocet_email_reakci" in campaign_df.columns:
                    aggregations["email_reakce"] = ("pocet_email_reakci", "sum")
                if "pocet_kampani" in campaign_df.columns:
                    aggregations["pocet_kampani"] = ("pocet_kampani", "sum")

                campaign_chart = (
                    campaign_df.groupby(campaign_column, dropna=False)
                    .agg(**aggregations)
                    .reset_index()
                    .sort_values("mira_navratu", ascending=False)
                )
                campaign_chart["vysledek"] = campaign_chart["mira_navratu"].ge(overall_return_rate).map({
                    True: "Fungovala",
                    False: "Slabší",
                })
                campaign_chart["mira_navratu_label"] = (campaign_chart["mira_navratu"] * 100).round(1)

                campaign_view = st.radio(
                    "Zobrazení kampaní",
                    options=[
                        "5 nejlepších",
                        "10 nejlepších",
                        "5 nejhorších",
                        "10 nejhorších",
                        "Všechny",
                    ],
                    horizontal=True,
                    key="campaign_performance_view",
                )
                if campaign_view == "5 nejlepších":
                    visible_campaign_chart = campaign_chart.head(5)
                elif campaign_view == "10 nejlepších":
                    visible_campaign_chart = campaign_chart.head(10)
                elif campaign_view == "5 nejhorších":
                    visible_campaign_chart = campaign_chart.tail(5).sort_values("mira_navratu", ascending=True)
                elif campaign_view == "10 nejhorších":
                    visible_campaign_chart = campaign_chart.tail(10).sort_values("mira_navratu", ascending=True)
                else:
                    visible_campaign_chart = campaign_chart

                st.vega_lite_chart(
                    visible_campaign_chart,
                    {
                        "mark": {"type": "bar", "tooltip": True},
                        "encoding": {
                            "x": {
                                "field": "mira_navratu",
                                "type": "quantitative",
                                "title": "Míra návratu",
                                "axis": {"format": ".0%"},
                            },
                            "y": {
                                "field": campaign_column,
                                "type": "nominal",
                                "title": campaign_label,
                                "sort": None,
                            },
                            "color": {
                                "field": "vysledek",
                                "type": "nominal",
                                "title": "Výsledek",
                                "scale": {
                                    "domain": ["Fungovala", "Slabší"],
                                    "range": ["#2563eb", "#dc2626"],
                                },
                            },
                        },
                    },
                    width="stretch",
                )
            else:
                st.info("Ve výběru nejsou vyplněná témata kampaní.")
        else:
            st.info(f"Pro graf chybí sloupce `{campaign_column}` nebo `vratil_se`.")

    st.divider()
    st.subheader("Hodnota zákazníků podle kampaní")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Kampaně podle útraty zákazníků")
        if {campaign_column, "celkova_utrata"}.issubset(dashboard_df.columns):
            spend_campaign_df = dashboard_df.dropna(subset=[campaign_column]).copy()
            spend_campaign_df["celkova_utrata"] = spend_campaign_df["celkova_utrata"].fillna(0)
            spend_campaign_chart = (
                spend_campaign_df.groupby(campaign_column, dropna=False)
                .agg(
                    pocet_zakazniku=("id_zakaznika", "count"),
                    celkova_utrata=("celkova_utrata", "sum"),
                    prumerna_utrata=("celkova_utrata", "mean"),
                )
                .reset_index()
                .query("pocet_zakazniku >= 3")
                .sort_values("celkova_utrata", ascending=False)
                .head(10)
            )
            spend_campaign_chart["prumerna_utrata"] = spend_campaign_chart["prumerna_utrata"].round(0)
            st.vega_lite_chart(
                spend_campaign_chart,
                {
                    "mark": {"type": "bar", "tooltip": True},
                    "encoding": {
                        "x": {
                            "field": "celkova_utrata",
                            "type": "quantitative",
                            "title": "Celková útrata",
                        },
                        "y": {
                            "field": campaign_column,
                            "type": "nominal",
                            "title": campaign_label,
                            "sort": "-x",
                        },
                        "color": {
                            "field": "prumerna_utrata",
                            "type": "quantitative",
                            "title": "Průměrná útrata",
                            "scale": {"scheme": "blues"},
                        },
                    },
                },
                width="stretch",
            )
        else:
            st.info(f"Pro graf chybí sloupce `{campaign_column}` nebo `celkova_utrata`.")

    with c2:
        st.subheader("Email engagement podle průměrné útraty")
        spend_email_chart = None
        if {"pocet_emailu", "celkova_utrata", campaign_return_column}.issubset(dashboard_df.columns):
            spend_email_df = dashboard_df.copy()
            spend_email_df["email_segment"] = "Bez emailu"
            spend_email_df.loc[spend_email_df["pocet_emailu"].fillna(0) > 0, "email_segment"] = "Email doručen"
            if "pocet_email_reakci" in spend_email_df.columns:
                spend_email_df.loc[
                    spend_email_df["pocet_email_reakci"].fillna(0) > 0,
                    "email_segment",
                ] = "Reakce na email"
            if "pocet_email_click" in spend_email_df.columns:
                spend_email_df.loc[
                    spend_email_df["pocet_email_click"].fillna(0) > 0,
                    "email_segment",
                ] = "Klik na email"
            if "pocet_bounce" in spend_email_df.columns:
                spend_email_df.loc[spend_email_df["pocet_bounce"].fillna(0) > 0, "email_segment"] = "Bounce"

            spend_email_chart = (
                spend_email_df.groupby("email_segment", dropna=False)
                .agg(
                    pocet_zakazniku=("id_zakaznika", "count"),
                    prumerna_utrata=("celkova_utrata", "mean"),
                    celkova_utrata=("celkova_utrata", "sum"),
                    mira_navratu=(campaign_return_column, "mean"),
                )
                .reset_index()
                .sort_values("prumerna_utrata", ascending=False)
            )
            spend_email_chart["prumerna_utrata"] = spend_email_chart["prumerna_utrata"].round(0)
            st.vega_lite_chart(
                spend_email_chart,
                {
                    "mark": {"type": "bar", "tooltip": True},
                    "encoding": {
                        "x": {
                            "field": "email_segment",
                            "type": "nominal",
                            "title": "Email segment",
                            "sort": "-y",
                        },
                        "y": {
                            "field": "prumerna_utrata",
                            "type": "quantitative",
                            "title": "Průměrná útrata",
                        },
                        "color": {
                            "field": "mira_navratu",
                            "type": "quantitative",
                            "title": "Míra návratu",
                            "scale": {"scheme": "blues"},
                        },
                    },
                },
                width="stretch",
            )
        else:
            st.info("Pro graf chybí sloupce `pocet_emailu`, `celkova_utrata` nebo `vratil_se`.")

    if spend_email_chart is not None:
        st.subheader("Tabulka útraty podle email engagementu")
        st.dataframe(spend_email_chart, width="stretch", hide_index=True)

    st.divider()
    st.subheader("Časování emailu a následná návštěva")

    if {"posledni_email", "posledni_rezervace"}.issubset(dashboard_df.columns):
        timing_df = dashboard_df.dropna(subset=["posledni_email", "posledni_rezervace"]).copy()
        timing_df["dny_email_rezervace"] = (
            timing_df["posledni_rezervace"] - timing_df["posledni_email"]
        ).dt.days
        timing_df = timing_df[timing_df["dny_email_rezervace"].between(-90, 180)]

        if not timing_df.empty:
            c1, c2 = st.columns(2)
            with c1:
                st.subheader("Doba od emailu do návštěvy")
                timing_after_email = timing_df[timing_df["dny_email_rezervace"] >= 0].copy()
                if not timing_after_email.empty:
                    timing_after_email["interval"] = pd.cut(
                        timing_after_email["dny_email_rezervace"],
                        bins=[0, 7, 14, 30, 60, 90, 180],
                        labels=["0-7 dní", "8-14 dní", "15-30 dní", "31-60 dní", "61-90 dní", "91-180 dní"],
                        include_lowest=True,
                    )
                    timing_chart = (
                        timing_after_email.groupby(["interval", "stav_navratu"], dropna=False)
                        .size()
                        .reset_index(name="pocet_zakazniku")
                    )
                    st.vega_lite_chart(
                        timing_chart,
                        {
                            "mark": {"type": "bar", "tooltip": True},
                            "encoding": {
                                "x": {"field": "interval", "type": "ordinal", "title": "Doba od emailu do návštěvy"},
                                "y": {"field": "pocet_zakazniku", "type": "quantitative", "title": "Počet zákazníků"},
                                "color": {
                                    "field": "stav_navratu",
                                    "type": "nominal",
                                    "title": "Stav",
                                    "scale": {
                                        "domain": ["Vrátil se", "Nevrátil se"],
                                        "range": ["#2563eb", "#dc2626"],
                                    },
                                },
                            },
                        },
                        width="stretch",
                    )
                else:
                    st.info("V aktuálním výběru nejsou návštěvy po posledním emailu.")

            with c2:
                st.subheader("Průměrná doba návratu podle kampaně")
                if campaign_column in timing_df.columns:
                    campaign_timing = timing_df[timing_df["dny_email_rezervace"] >= 0].dropna(
                        subset=[campaign_column]
                    )
                    if not campaign_timing.empty:
                        campaign_timing_chart = (
                            campaign_timing.groupby(campaign_column, dropna=False)
                            .agg(
                                pocet_zakazniku=("id_zakaznika", "count"),
                                prumer_dni_do_rezervace=("dny_email_rezervace", "mean"),
                                mira_navratu=(campaign_return_column, "mean"),
                            )
                            .reset_index()
                            .query("pocet_zakazniku >= 3")
                            .sort_values("prumer_dni_do_rezervace", ascending=True)
                            .head(10)
                        )
                        campaign_timing_chart["prumer_dni_do_rezervace"] = campaign_timing_chart[
                            "prumer_dni_do_rezervace"
                        ].round(1)
                        st.vega_lite_chart(
                            campaign_timing_chart,
                            {
                                "mark": {"type": "bar", "tooltip": True},
                                "encoding": {
                                    "x": {
                                        "field": "prumer_dni_do_rezervace",
                                        "type": "quantitative",
                                        "title": "Průměr dní od emailu do rezervace",
                                    },
                                    "y": {
                                        "field": campaign_column,
                                        "type": "nominal",
                                        "title": campaign_label,
                                        "sort": "x",
                                    },
                                    "color": {
                                        "field": "mira_navratu",
                                        "type": "quantitative",
                                        "title": "Míra návratu",
                                        "scale": {"scheme": "blues"},
                                    },
                                },
                            },
                            width="stretch",
                        )
                    else:
                        st.info("V aktuálním výběru nejsou kampaně s návštěvou po emailu.")
                else:
                    st.info(f"Pro graf chybí sloupec `{campaign_column}`.")
        else:
            st.info("Pro vztah emailu a návštěvy nejsou v aktuálním výběru vhodná data.")
    else:
        st.info("Pro časový vztah chybí sloupce `posledni_email` nebo `posledni_rezervace`.")

    st.divider()
    st.subheader("Detailní tabulka kampaní")
    if {campaign_column, campaign_return_column}.issubset(dashboard_df.columns):
        campaign_table = dashboard_df.dropna(subset=[campaign_column]).copy()
        if not campaign_table.empty:
            aggregations = {
                "pocet_zakazniku": ("id_zakaznika", "count"),
                "vratilo_se": (campaign_return_column, "sum"),
                "mira_navratu": (campaign_return_column, "mean"),
            }
            if "celkova_utrata" in campaign_table.columns:
                aggregations["celkova_utrata"] = ("celkova_utrata", "sum")
                aggregations["prumerna_utrata"] = ("celkova_utrata", "mean")
            if "pravdepodobnost_navratu" in campaign_table.columns:
                aggregations["prumerna_pravdepodobnost_navratu"] = ("pravdepodobnost_navratu", "mean")
            if "churn_risk" in campaign_table.columns:
                aggregations["prumerny_churn"] = ("churn_risk", "mean")
            if "pocet_email_reakci" in campaign_table.columns:
                aggregations["email_reakce"] = ("pocet_email_reakci", "sum")

            group_columns = [campaign_column]
            if "posledni_email_predmet" in campaign_table.columns:
                group_columns.append("posledni_email_predmet")

            campaign_table = (
                campaign_table.groupby(group_columns, dropna=False)
                .agg(**aggregations)
                .reset_index()
                .sort_values(["mira_navratu", "pocet_zakazniku"], ascending=False)
            )
            for column in [
                "mira_navratu",
                "prumerna_utrata",
                "prumerna_pravdepodobnost_navratu",
                "prumerny_churn",
            ]:
                if column in campaign_table.columns:
                    campaign_table[column] = campaign_table[column].round(3)

            st.dataframe(campaign_table, width="stretch", hide_index=True)
        else:
            st.info("Ve výběru nejsou vyplněné kampaně.")
    else:
        st.info(f"Pro tabulku chybí sloupce `{campaign_column}` nebo `vratil_se`.")

def show_churn_explorer(filtered: pd.DataFrame) -> None:
    st.subheader("Hodnotní zákazníci s vysokým rizikem")

    columns = [
        "id_zakaznika",
        "churn_risk",
        "churn_segment",
        "priorita_kontaktu",
        "je_v_klubu",
        "segment",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "pocet_uctu",
        "celkova_utrata",
        "prumerna_utrata_na_ucet",
        "oblibena_restaurace",
        "tema_kampane",
    ]
    columns = [column for column in columns if column in filtered.columns]

    table = filtered[columns].copy()
    if "churn_risk" in table.columns:
        table["churn_risk"] = table["churn_risk"].round(3)
    table = table.sort_values(
        by=[column for column in ["churn_risk", "celkova_utrata"] if column in table.columns],
        ascending=False,
    )

    st.dataframe(table.head(200), width="stretch", hide_index=True)

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        chart_data = filtered[["churn_risk", "celkova_utrata"]].dropna()
        st.subheader("Churn risk vs útrata")
        st.scatter_chart(chart_data, x="churn_risk", y="celkova_utrata")
    with c2:
        chart_data = filtered[["dny_od_posledni_rezervace", "churn_risk"]].dropna()
        st.subheader("Recency vs churn")
        st.scatter_chart(chart_data, x="dny_od_posledni_rezervace", y="churn_risk")


def show_segmentation(filtered: pd.DataFrame) -> None:
    c1, c2, c3 = st.columns(3)
    with c1:
        value_counts_table(filtered, "kampanovy_segment", "Kampaňové segmenty", 15)
    with c2:
        value_counts_table(filtered, "nejcastejsi_kategorie_polozky", "Objednávkové kategorie", 15)
    with c3:
        value_counts_table(filtered, "oblibeny_casovy_usek", "Oblíbený čas")

    st.divider()
    st.subheader("Segmenty podle hodnoty")
    if {"kampanovy_segment", "celkova_utrata", "id_zakaznika"}.issubset(filtered.columns):
        table = (
            filtered.groupby("kampanovy_segment")
            .agg(
                pocet=("id_zakaznika", "count"),
                utrata=("celkova_utrata", "sum"),
                prumerny_churn=("churn_risk", "mean"),
                prumerny_pocet_rezervaci=("pocet_rezervaci", "mean"),
            )
            .reset_index()
            .sort_values("utrata", ascending=False)
        )
        table["prumerny_churn"] = table["prumerny_churn"].round(3)
        table["prumerny_pocet_rezervaci"] = table["prumerny_pocet_rezervaci"].round(1)
        st.dataframe(table, width="stretch", hide_index=True)


def show_email_engagement(filtered: pd.DataFrame) -> None:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Emailů", format_number(filtered.get("pocet_emailu", pd.Series(dtype=float)).sum()))
    c2.metric("Reakcí", format_number(filtered.get("pocet_email_reakci", pd.Series(dtype=float)).sum()))
    c3.metric("Kliků", format_number(filtered.get("pocet_email_click", pd.Series(dtype=float)).sum()))
    c4.metric("Bounce", format_number(filtered.get("pocet_bounce", pd.Series(dtype=float)).sum()))

    st.divider()
    columns = [
        "id_zakaznika",
        "churn_segment",
        "priorita_kontaktu",
        "email_marketing_allowed",
        "email_suppression_reason",
        "pocet_emailu",
        "pocet_kampani",
        "pocet_email_reakci",
        "pocet_email_read",
        "pocet_email_click",
        "pocet_bounce",
        "email_response_rate",
        "email_click_rate",
        "email_bounce_rate",
        "posledni_email",
        "posledni_email_reakce",
    ]
    columns = [column for column in columns if column in filtered.columns]
    table = filtered[columns].copy()
    for column in ["email_response_rate", "email_click_rate", "email_bounce_rate"]:
        if column in table.columns:
            table[column] = table[column].round(3)
    table = table.sort_values(
        by=[column for column in ["email_click_rate", "pocet_email_click"] if column in table.columns],
        ascending=False,
    )
    st.dataframe(table.head(300), width="stretch", hide_index=True)


def show_customer_table(filtered: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "id_zakaznika",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "priorita_kontaktu",
        "kampanovy_segment",
        "podsegment_kampane",
        "tema_kampane",
        "je_v_klubu",
        "segment",
        "customer_segment_type",
        "oblibena_restaurace",
        "oblibeny_casovy_usek",
        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "pocet_uctu",
        "celkova_utrata",
        "pocet_emailu",
        "pocet_email_click",
        "email_marketing_allowed",
        "email_suppression_reason",
        "doporučená_akce",
    ]
    columns = [column for column in columns if column in filtered.columns]
    table = filtered[columns].copy()
    for column in ["churn_risk", "pravdepodobnost_navratu"]:
        if column in table.columns:
            table[column] = table[column].round(3)
    st.dataframe(table, width="stretch", hide_index=True)
    return table


def metric_row(customer: pd.Series) -> None:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Churn risk", format_percent(customer.get("churn_risk", pd.NA)))
    c2.metric("Návrat", format_percent(customer.get("pravdepodobnost_navratu", pd.NA)))
    c3.metric("Rezervace", format_number(customer.get("pocet_rezervaci", pd.NA)))
    c4.metric("Útrata", format_money(customer.get("celkova_utrata", pd.NA)))
    c5.metric("Email click rate", format_percent(customer.get("email_click_rate", pd.NA)))


def show_customer_detail(filtered: pd.DataFrame) -> None:
    if filtered.empty:
        st.info("Ve výběru není žádný zákazník.")
        return

    selected_customer = st.selectbox(
        "Vyber zákazníka",
        options=filtered["id_zakaznika"].astype(str).tolist(),
    )
    customer = filtered[filtered["id_zakaznika"].astype(str) == selected_customer].iloc[0]

    metric_row(customer)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("Profil")
        profile = {
            "ID zákazníka": customer.get("id_zakaznika", "-"),
            "Riziko": customer.get("churn_segment", "-"),
            "Priorita": customer.get("priorita_kontaktu", "-"),
            "Je v klubu": customer.get("je_v_klubu", "-"),
            "Segment": customer.get("segment", "-"),
            "Typ zákazníka": customer.get("customer_segment_type", "-"),
            "Local prospect": customer.get("is_local_prospect", "-"),
        }
        st.dataframe(key_value_table(profile), hide_index=True)

    with c2:
        st.subheader("Návštěvy a útrata")
        visits = {
            "Oblíbená restaurace": customer.get("oblibena_restaurace", "-"),
            "Oblíbený čas": customer.get("oblibeny_casovy_usek", "-"),
            "Poslední rezervace": customer.get("posledni_rezervace", "-"),
            "Dny od poslední rezervace": customer.get("dny_od_posledni_rezervace", "-"),
            "POS navstevy": customer.get("pocet_uctu", "-"),
            "Prumer na POS navstevu": customer.get("prumerna_utrata_na_ucet", "-"),
            "Top kategorie": customer.get("nejcastejsi_kategorie_polozky", "-"),
        }
        st.dataframe(key_value_table(visits), hide_index=True)

    with c3:
        st.subheader("Email")
        email = {
            "Emailů": customer.get("pocet_emailu", "-"),
            "Kampaní": customer.get("pocet_kampani", "-"),
            "Reakcí": customer.get("pocet_email_reakci", "-"),
            "Read": customer.get("pocet_email_read", "-"),
            "Click": customer.get("pocet_email_click", "-"),
            "Bounce": customer.get("pocet_bounce", "-"),
            "Mailing povolen": customer.get("email_marketing_allowed", "-"),
            "Duvod blokace": customer.get("email_suppression_reason", "-"),
            "Poslední reakce": customer.get("posledni_email_reakce", "-"),
        }
        st.dataframe(key_value_table(email), hide_index=True)

    st.subheader("Doporučení pro kampaň")
    recommendation = {
        "Kampaňový segment": customer.get("kampanovy_segment", "-"),
        "Podsegment": customer.get("podsegment_kampane", "-"),
        "Téma": customer.get("tema_kampane", "-"),
        "Emailový úhel": customer.get("emailovy_uhel", "-"),
        "Doporučená akce": customer.get("doporučená_akce", "-"),
        "Personalizační důvod": customer.get("personalizacni_duvod", "-"),
    }
    st.dataframe(key_value_table(recommendation, first_column="Pole"), width="stretch", hide_index=True)


def show_export(filtered: pd.DataFrame) -> None:
    st.subheader("Export vybraných zákazníků")
    st.write(f"Počet zákazníků ve výběru: **{len(filtered)}**")

    default_columns = [
        "id_zakaznika",
        "churn_risk",
        "pravdepodobnost_navratu",
        "churn_segment",
        "priorita_kontaktu",
        "kampanovy_segment",
        "podsegment_kampane",
        "tema_kampane",
        "emailovy_uhel",
        "doporučená_akce",
        "personalizacni_duvod",
        "je_v_klubu",
        "segment",
        "customer_segment_type",
        "oblibena_restaurace",
        "oblibeny_casovy_usek",
        "posledni_rezervace",
        "dny_od_posledni_rezervace",
        "pocet_rezervaci",
        "pocet_uctu",
        "celkova_utrata",
        "pocet_emailu",
        "pocet_email_click",
        "email_click_rate",
        "email_marketing_allowed",
        "email_suppression_reason",
    ]
    default_columns = [column for column in default_columns if column in filtered.columns]

    selected_columns = st.multiselect(
        "Sloupce exportu",
        options=filtered.columns.tolist(),
        default=default_columns,
    )
    export_df = filtered[selected_columns].copy() if selected_columns else filtered.copy()

    st.dataframe(export_df, width="stretch", hide_index=True)
    st.download_button(
        label="Stáhnout CSV",
        data=get_csv_download(export_df),
        file_name="selected_customers_for_campaign.csv",
        mime="text/csv",
    )


def preview_import_files(paths: list[Path]) -> pd.DataFrame:
    from src.database.connection import connect
    from src.imports.batch import file_hash_exists
    from src.imports.period_validation import check_period_overlap
    from src.imports.validation import preview_file

    rows = []
    with connect() as connection:
        for path in paths:
            preview = preview_file(path)
            detected_schema = preview.detected_schema
            duplicate_file = bool(preview.file_hash) and file_hash_exists(connection, preview.file_hash)
            warnings = list(preview.warnings)

            if detected_schema is not None and not preview.errors:
                period_check = check_period_overlap(connection, path, detected_schema)
                warnings.extend(period_check.warnings)

            rows.append({
                "soubor": path.name,
                "status": "duplicate" if duplicate_file else preview.status,
                "zdroj": detected_schema.source_system if detected_schema else "unknown",
                "typ": detected_schema.file_type if detected_schema else "unknown",
                "radku": preview.row_count,
                "sloupcu": preview.column_count,
                "duplicate_file": duplicate_file,
                "chyby": "; ".join(preview.errors),
                "varovani": "; ".join(warnings),
                "path": str(path),
            })

    return pd.DataFrame(rows)


def render_pipeline_report(report: dict) -> None:
    status = report.get("status", "unknown")
    if status == "passed":
        st.success("Import a refresh doběhl úspěšně.")
    else:
        st.error("Import nebo refresh selhal.")

    st.caption(f"Report: {report.get('report_path', '-')}")

    rows = []
    for step in report.get("steps", []):
        result = step.get("result")
        if isinstance(result, dict):
            result_text = ", ".join(f"{key}: {value}" for key, value in result.items())
        else:
            result_text = str(result)

        rows.append({
            "krok": step.get("step"),
            "status": step.get("status"),
            "trvani_s": step.get("duration_seconds"),
            "vysledek": result_text,
            "chyba": step.get("error"),
        })

    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def show_import_page() -> None:
    st.subheader("Import nových dat")

    status = get_database_status()
    dates = status["dates"]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Zákazníků v martu", format_number(status["counts"]["mart_customer_marketing"]))
    c2.metric("Poslední rezervace", str(dates["posledni_rezervace"] or "-"))
    c3.metric("Poslední objednávka", str(dates["posledni_objednavka"] or "-"))
    c4.metric("Poslední email", str(dates["posledni_email"] or "-"))
    c5.metric("Score date", str(dates["score_date"] or "-"))

    with st.expander("Poslední importy a refresh stav", expanded=False):
        if status["last_imports"].empty:
            st.info("Zatím nejsou uložené žádné import batch záznamy.")
        else:
            st.dataframe(status["last_imports"], width="stretch", hide_index=True)

        count_rows = [{"tabulka": table, "radku": count} for table, count in status["counts"].items()]
        st.dataframe(pd.DataFrame(count_rows), width="stretch", hide_index=True)

    st.divider()

    uploaded_files = st.file_uploader(
        "Vyber CSV exporty ze zdrojových systémů",
        type=["csv"],
        accept_multiple_files=True,
    )

    if not uploaded_files:
        st.info("Nahraj jeden nebo více CSV souborů z Apetee, POS nebo Mailkitu.")
        return

    if "import_preview_paths" not in st.session_state:
        st.session_state["import_preview_paths"] = []
    if "import_preview_df" not in st.session_state:
        st.session_state["import_preview_df"] = pd.DataFrame()

    if st.button("Zkontrolovat soubory", type="primary"):
        paths = save_uploaded_files(uploaded_files)
        preview_df = preview_import_files(paths)
        st.session_state["import_preview_paths"] = [str(path) for path in paths]
        st.session_state["import_preview_df"] = preview_df

    preview_df = st.session_state.get("import_preview_df", pd.DataFrame())
    preview_paths = st.session_state.get("import_preview_paths", [])

    if preview_df.empty:
        return

    st.subheader("Preview importu")
    display_columns = [
        "soubor",
        "status",
        "zdroj",
        "typ",
        "radku",
        "sloupcu",
        "duplicate_file",
        "chyby",
        "varovani",
    ]
    st.dataframe(preview_df[display_columns], width="stretch", hide_index=True)

    has_errors = preview_df["chyby"].astype(str).str.strip().ne("").any()
    has_unknown = preview_df["typ"].eq("unknown").any()
    has_duplicates = preview_df["duplicate_file"].any()

    if has_errors or has_unknown:
        st.error("Import nejde spustit, dokud soubory obsahují chyby nebo neznámý typ exportu.")
        return

    if has_duplicates:
        st.warning("Některé soubory už byly dříve importované. Ve výchozím režimu se duplicate file hash zablokuje.")

    force_import = st.checkbox(
        "Povolit opakovaný import stejného souboru",
        value=False,
        help="Používej jen při testování. Běžně má zůstat vypnuté.",
    )

    confirmed = st.checkbox("Potvrzuji import a přepočet databáze")

    can_run_import = confirmed and not (has_duplicates and not force_import)

    if has_duplicates and not force_import:
        st.info("Pro spuštění importu odstraň duplicitní soubory nebo zapni volbu pro opakovaný import stejného souboru.")

    if st.button("Spustit import a refresh", disabled=not can_run_import):
        from src.pipelines.run_local_refresh import run_local_refresh

        with st.spinner("Importuji soubory, přepočítávám core/features/scoring/mart..."):
            report = run_local_refresh(
                import_paths=preview_paths,
                created_by="streamlit_user",
                force_import=force_import,
            )

        load_data.clear()
        st.session_state["last_import_report"] = report
        render_pipeline_report(report)

    if "last_import_report" in st.session_state:
        with st.expander("Poslední report v této session", expanded=False):
            render_pipeline_report(st.session_state["last_import_report"])


def main() -> None:
    st.markdown("""
            <style>
            [data-testid="stSidebarCollapseButton"] {
            opacity: 1 !important;
            visibility: visible !important;
            }
            
            [data-testid="stMetricLabel"] {
                letter-spacing: 1px;
                font-size: 0.9rem;
            }
            
            [data-testid="stDataFrame"], [data-testid="stVegaLiteChart"] {
                border: 1px solid #e8e5df;
                border-radius: 8px;
            }
            
            div[data-baseweb="tab-list"] {
            gap: 35px; 
            }
            
            button[data-baseweb="tab"] {
            position: relative;
            }
            
            button[data-baseweb="tab"]:not(:last-child)::after {
            content: "|";
            position: absolute;
            right: -15px; /* Umístění přesně do mezery mezi taby */
            color: #b0a89e; /* Elegantní šedobéžová barva pro čáru */
            font-weight: 300;
            font-size: 1rem;
            top: 50%;
            transform: translateY(-50%);
            pointer-events: none;
            }
            </style>
        """, unsafe_allow_html=True)

    import base64

    def get_base64_image(image_path) -> str:
        if image_path.exists():
            with open(image_path, "rb") as img_file:
                return base64.b64encode(img_file.read()).decode()
        return ""

    logo_z_base64 = get_base64_image(APP_DIR / "logo_v_zatisi.png")
    logo_m_base64 = get_base64_image(APP_DIR / "logo_mlynec.png")

    logos_html = "<div style='display: flex; justify-content: center; align-items: center; gap: 20px;'>"
    if logo_z_base64:
        logos_html += f"<img src='data:image/png;base64,{logo_z_base64}' style='height: 65px; width: auto; object-fit: contain;'>"
    if logo_m_base64:
        logos_html += f"<img src='data:image/png;base64,{logo_m_base64}' style='height: 65px; width: auto; object-fit: contain;'>"
    logos_html += "</div>"

    st.sidebar.markdown(
        f"""
        {logos_html}
        <div style='text-align: center; margin-bottom: 30px;'>
            <h2 style='color: #332f2c; margin-bottom: 0px; font-family: serif; letter-spacing: 2px;'>ZÁTIŠÍ GROUP</h2>
            <span style='color: #cba153; font-size: 10px; letter-spacing: 4px; text-transform: uppercase;'>Dashboard</span>
        </div>
        """,
        unsafe_allow_html=True
    )

    section = st.sidebar.radio(
        "Sekce",
        options=["Analýza zákazníků", "Import dat"],
        index=0,
    )

    if section == "Import dat":
        st.title("Import dat")
        show_import_page()
        return

    st.title("Churn zákazníků a výkonnost kampaní")

    try:
        df, data_source = load_data()
    except FileNotFoundError:
        st.error(f"Soubor neexistuje: {DATABASE_PATH}")
        st.stop()

    st.caption(f"Zdroj dat: {data_source} | Zákazníků v datech: {format_number(len(df))}")

    filtered = apply_filters(df)
    show_kpis(filtered)
    st.divider()

    tabs = st.tabs([
        "Přehled",
        "Analýza",
        "Detail churnu",
        "Segmentace",
        "E-mailová interakce",
        "Zákazníci",
        "Zákazník 360°",
        "Export",
    ])

    with tabs[0]:
        show_overview(filtered)
    with tabs[1]:
        show_analysis(filtered)
    with tabs[2]:
        show_churn_explorer(filtered)
    with tabs[3]:
        show_segmentation(filtered)
    with tabs[4]:
        show_email_engagement(filtered)
    with tabs[5]:
        show_customer_table(filtered)
    with tabs[6]:
        show_customer_detail(filtered)
    with tabs[7]:
        show_export(filtered)


if __name__ == "__main__":
    main()






