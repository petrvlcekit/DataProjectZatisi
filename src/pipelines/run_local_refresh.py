import argparse
import json
from datetime import datetime
from pathlib import Path
from time import perf_counter

from src.database.connection import PROJECT_DIR, connect
from src.database.schema import initialize_schema
from src.imports.import_staging import import_file_to_staging
from src.modeling.score_customers_from_features import score_customers_from_features
from src.transformations.core.build_core import build_core
from src.transformations.features.build_customer_features import build_customer_features
from src.transformations.marts.build_marketing_mart import build_marketing_mart


REPORT_DIR = PROJECT_DIR / "data" / "artifacts" / "pipeline_runs"


def timed_step(name: str, func) -> dict:
    started_at = datetime.now()
    start = perf_counter()

    try:
        result = func()
        status = "passed"
        error = None
    except Exception as exc:
        result = None
        status = "failed"
        error = str(exc)

    finished_at = datetime.now()

    return {
        "step": name,
        "status": status,
        "started_at": started_at.isoformat(timespec="seconds"),
        "finished_at": finished_at.isoformat(timespec="seconds"),
        "duration_seconds": round(perf_counter() - start, 2),
        "result": result,
        "error": error,
    }


def get_table_count(connection, table_name: str) -> int:
    return connection.execute(f"SELECT count(*) FROM {table_name}").fetchone()[0]


def validate_refresh() -> dict:
    checks = []

    with connect() as connection:
        initialize_schema(connection)

        core_customers = get_table_count(connection, "core_customers")
        features = get_table_count(connection, "features_customer_current")
        scores = get_table_count(connection, "ml_customer_churn_scores")
        mart = get_table_count(connection, "mart_customer_marketing")

        duplicate_features = connection.execute(
            "SELECT count(*) - count(DISTINCT customer_id) FROM features_customer_current"
        ).fetchone()[0]
        duplicate_mart = connection.execute(
            "SELECT count(*) - count(DISTINCT id_zakaznika) FROM mart_customer_marketing"
        ).fetchone()[0]
        private_local_club_errors = connection.execute(
            """
            SELECT count(*)
            FROM mart_customer_marketing
            WHERE lower(segment) IN ('private', 'local')
              AND je_v_klubu = 'ano'
            """
        ).fetchone()[0]
        invalid_probabilities = connection.execute(
            """
            SELECT count(*)
            FROM mart_customer_marketing
            WHERE churn_risk < 0
               OR churn_risk > 1
               OR pravdepodobnost_navratu < 0
               OR pravdepodobnost_navratu > 1
            """
        ).fetchone()[0]

    checks.append({
        "name": "features_match_core_customers",
        "status": "passed" if features == core_customers else "failed",
        "expected": core_customers,
        "actual": features,
    })
    checks.append({
        "name": "mart_matches_scores",
        "status": "passed" if mart == scores else "failed",
        "expected": scores,
        "actual": mart,
    })
    checks.append({
        "name": "features_have_unique_customers",
        "status": "passed" if duplicate_features == 0 else "failed",
        "actual": duplicate_features,
    })
    checks.append({
        "name": "mart_has_unique_customers",
        "status": "passed" if duplicate_mart == 0 else "failed",
        "actual": duplicate_mart,
    })
    checks.append({
        "name": "private_local_are_not_club",
        "status": "passed" if private_local_club_errors == 0 else "failed",
        "actual": private_local_club_errors,
    })
    checks.append({
        "name": "mart_probabilities_are_valid",
        "status": "passed" if invalid_probabilities == 0 else "failed",
        "actual": invalid_probabilities,
    })

    return {
        "status": "passed" if all(check["status"] == "passed" for check in checks) else "failed",
        "counts": {
            "core_customers": core_customers,
            "features_customer_current": features,
            "ml_customer_churn_scores": scores,
            "mart_customer_marketing": mart,
        },
        "checks": checks,
    }


def write_report(report: dict) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = REPORT_DIR / f"local_refresh_{timestamp}.json"
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def run_local_refresh(
    import_paths: list[str] | None = None,
    created_by: str | None = None,
    force_import: bool = False,
    skip_core: bool = False,
    skip_features: bool = False,
    skip_scoring: bool = False,
    skip_mart: bool = False,
) -> dict:
    # Full local refresh entrypoint used by CLI and Streamlit.
    # Optional source files are appended to staging first; then the derived
    # analytical layers are rebuilt in order. Model training is intentionally
    # excluded: this pipeline only refreshes scores from existing model files.
    started_at = datetime.now()
    steps = []

    def previous_steps_passed() -> bool:
        return all(step["status"] == "passed" for step in steps)

    for path in import_paths or []:
        steps.append(
            timed_step(
                f"import_staging:{path}",
                lambda path=path: import_file_to_staging(
                    path,
                    created_by=created_by,
                    force=force_import,
                ),
            )
        )
        if steps[-1]["status"] == "failed":
            break

    if previous_steps_passed():
        if not skip_core:
            steps.append(timed_step("build_core", build_core))
        if not skip_features and previous_steps_passed():
            steps.append(timed_step("build_customer_features", build_customer_features))
        if not skip_scoring and previous_steps_passed():
            steps.append(timed_step("score_customers_from_features", score_customers_from_features))
        if not skip_mart and previous_steps_passed():
            steps.append(timed_step("build_marketing_mart", build_marketing_mart))
        if previous_steps_passed():
            steps.append(timed_step("validate_refresh", validate_refresh))

    status = "passed"
    if any(step["status"] == "failed" for step in steps):
        status = "failed"
    elif steps and steps[-1]["step"] == "validate_refresh" and steps[-1]["result"]["status"] != "passed":
        status = "failed"

    report = {
        "pipeline": "local_refresh",
        "status": status,
        "started_at": started_at.isoformat(timespec="seconds"),
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "import_paths": import_paths or [],
        "skip_core": skip_core,
        "skip_features": skip_features,
        "skip_scoring": skip_scoring,
        "skip_mart": skip_mart,
        "ml_note": "Existing trained model files are reused. Training is not run; scoring is refreshed from features_customer_current.",
        "steps": steps,
    }
    report_path = write_report(report)
    report["report_path"] = str(report_path)

    return report


def print_report(report: dict) -> None:
    print("=" * 80)
    print("LOCAL REFRESH PIPELINE")
    print("=" * 80)
    print(f"Status: {report['status'].upper()}")
    print(f"Report: {report['report_path']}")
    print()

    for step in report["steps"]:
        print(f"[{step['status'].upper()}] {step['step']} ({step['duration_seconds']}s)")
        if step["result"] is not None:
            print(f"  Result: {step['result']}")
        if step["error"]:
            print(f"  Error: {step['error']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the local DuckDB analytical refresh pipeline."
    )
    parser.add_argument(
        "--import-file",
        action="append",
        default=[],
        help="Optional raw CSV file to import into staging before refreshing analytical layers. Can be used multiple times.",
    )
    parser.add_argument("--created-by", default=None, help="Optional user name for import metadata.")
    parser.add_argument("--force-import", action="store_true", help="Allow importing duplicate file hashes.")
    parser.add_argument("--skip-core", action="store_true", help="Skip core layer rebuild.")
    parser.add_argument("--skip-features", action="store_true", help="Skip feature layer rebuild.")
    parser.add_argument("--skip-scoring", action="store_true", help="Skip ML scoring refresh.")
    parser.add_argument("--skip-mart", action="store_true", help="Skip marketing mart rebuild.")
    args = parser.parse_args()

    report = run_local_refresh(
        import_paths=args.import_file,
        created_by=args.created_by,
        force_import=args.force_import,
        skip_core=args.skip_core,
        skip_features=args.skip_features,
        skip_scoring=args.skip_scoring,
        skip_mart=args.skip_mart,
    )
    print_report(report)

    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
