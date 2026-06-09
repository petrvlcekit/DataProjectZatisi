from src.database.connection import connect, DEFAULT_DATABASE_PATH
from src.database.schema import initialize_schema


def main() -> None:
    with connect() as connection:
        initialize_schema(connection)

    print(f"Local database initialized: {DEFAULT_DATABASE_PATH}")


if __name__ == "__main__":
    main()
