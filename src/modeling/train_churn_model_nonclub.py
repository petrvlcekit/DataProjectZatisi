from pathlib import Path
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix
from sklearn.ensemble import RandomForestClassifier
import joblib


# LEGACY / REFERENCE SCRIPT
# Trains the original CSV-based demo model for non-club customers.
# Not called by the current DuckDB refresh pipeline.
# Current runtime scoring lives in score_customers_from_features.py.

PROJECT_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
MODELS_DIR = PROJECT_DIR / "models"

MODELS_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILE = "customer_model_dataset.csv"
MODEL_FILE = "churn_model_nonclub_random_forest.joblib"


def load_dataset() -> pd.DataFrame:
    return pd.read_csv(
        PROCESSED_DIR / INPUT_FILE,
        sep=";",
        encoding="utf-8-sig",
        low_memory=False
    )


def prepare_model_data(df: pd.DataFrame):
    df = df.copy()

    # Bereme jen zákazníky mimo klub
    df = df[df["je_v_klubu"] == "ne"].copy()

    print()
    print("Filtr: pouze zákazníci mimo klub")
    print(f"Počet neklubových zákazníků: {len(df)}")

    if len(df) == 0:
        raise ValueError("Po filtrování nezůstal žádný neklubový zákazník.")

    target_col = "vratil_se"

    # U neklubových zákazníků nechceme používat klubové ani objednávkové features,
    # protože objednávky máme jen pro klubové zákazníky.
    base_drop_columns = [
        # identifikátory a target
        "id_zakaznika",
        "vratil_se",
        "pocet_budoucich_rezervaci",

        # datumové kontrolní sloupce
        "prvni_rezervace",
        "posledni_rezervace",
        "posledni_email",
        "posledni_email_reakce",

        # klubové informace
        "je_v_klubu",
        "segment",

        # původní objednávkové features
        "pocet_objednanych_polozek",
        "pocet_uctu",
        "celkova_utrata",
        "prumerna_utrata_polozka",
        "median_utrata_polozka",
        "oblibeny_jazyk",
        "oblibeny_typ_navstevy",

        # nové objednávkové agregace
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

    # Automaticky zahodíme všechny podíly objednávkových kategorií
    order_prefix_drop_columns = [
        col for col in df.columns
        if col.startswith("podil_obj_")
        or col.startswith("podil_utrata_")
    ]

    drop_columns = base_drop_columns + order_prefix_drop_columns
    drop_columns = [col for col in drop_columns if col in df.columns]

    X = df.drop(columns=drop_columns)
    y = df[target_col]

    categorical_columns = X.select_dtypes(include=["object", "string"]).columns.tolist()
    numeric_columns = X.select_dtypes(include=["number", "bool"]).columns.tolist()

    return df, X, y, numeric_columns, categorical_columns


def main() -> None:
    print("Načítám dataset...")
    df = load_dataset()

    print(f"Počet zákazníků celkem: {len(df)}")
    print(f"Počet sloupců: {df.shape[1]}")

    print()
    print("Distribuce zákazníků podle klubu:")
    print(df["je_v_klubu"].value_counts(dropna=False))

    df_filtered, X, y, numeric_columns, categorical_columns = prepare_model_data(df)

    print()
    print("Distribuce targetu pro neklubové zákazníky:")
    print(y.value_counts(dropna=False))
    print(y.value_counts(normalize=True, dropna=False))

    if y.nunique() < 2:
        raise ValueError("Target má jen jednu třídu. Model pro neklubové zákazníky nejde natrénovat.")

    print()
    print("Numerické sloupce použité v modelu:")
    print(numeric_columns)

    print()
    print("Kategorické sloupce použité v modelu:")
    print(categorical_columns)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.25,
        random_state=42,
        stratify=y
    )

    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_columns),
            ("cat", categorical_transformer, categorical_columns),
        ]
    )

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=8,
        min_samples_leaf=10,
        random_state=42,
        class_weight="balanced",
        n_jobs=-1
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", model),
        ]
    )

    print()
    print("Trénuji model pro neklubové zákazníky...")
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    y_proba = pipeline.predict_proba(X_test)[:, 1]

    print()
    print("Vyhodnocení modelu pro neklubové zákazníky:")
    print(classification_report(y_test, y_pred))

    print("Confusion matrix:")
    print(confusion_matrix(y_test, y_pred))

    auc = roc_auc_score(y_test, y_proba)

    print()
    print(f"ROC AUC: {auc:.4f}")

    output_path = MODELS_DIR / MODEL_FILE

    joblib.dump(
        {
            "pipeline": pipeline,
            "model_type": "nonclub",
            "numeric_columns": numeric_columns,
            "categorical_columns": categorical_columns,
            "input_columns": X.columns.tolist(),
            "filter": "je_v_klubu == ne",
            "training_rows": len(df_filtered),
            "target_distribution": y.value_counts(dropna=False).to_dict(),
            "roc_auc": auc,
        },
        output_path
    )

    print()
    print(f"Model uložen do: {output_path}")


if __name__ == "__main__":
    main()
