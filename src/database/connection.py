from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]
WAREHOUSE_DIR = PROJECT_DIR / "data" / "warehouse"
DEFAULT_DATABASE_PATH = WAREHOUSE_DIR / "zatisi_analytics.duckdb"


def get_database_path(path: str | Path | None = None) -> Path:
    if path is None:
        return DEFAULT_DATABASE_PATH

    return Path(path)


def connect(path: str | Path | None = None):
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is not installed. Run: .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt"
        ) from exc

    database_path = get_database_path(path)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    return duckdb.connect(str(database_path))

