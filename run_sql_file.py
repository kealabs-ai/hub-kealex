"""Apply a migration only to an explicitly isolated, local MySQL database."""

import argparse
import os
import re
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url

ROOT = Path(__file__).resolve().parent
MIGRATIONS_ROOT = ROOT / "migrations"
ISOLATED_URL_ENV = "KEALEX_ISOLATED_MIGRATION_DATABASE_URL"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}
ISOLATED_SCHEMA_MARKER = re.compile(r"(^|_)(test|rehearsal|isolated)($|_)", re.IGNORECASE)


def validate_isolated_target(database_url: str, application_database_url: str | None = None) -> URL:
    """Reject non-MySQL, non-loopback, and non-test targets before connecting."""
    try:
        target = make_url(database_url)
    except Exception as exc:
        raise ValueError("Invalid isolated database URL") from exc

    if target.drivername not in {"mysql", "mysql+pymysql"}:
        raise ValueError("Only a local MySQL target is allowed")
    if (target.host or "").lower() not in LOOPBACK_HOSTS:
        raise ValueError("Migration target must be loopback; shared or remote databases are forbidden")
    if not target.database or not ISOLATED_SCHEMA_MARKER.search(target.database):
        raise ValueError("Database name must identify a test, rehearsal, or isolated schema")

    if application_database_url:
        try:
            application_target = make_url(application_database_url)
        except Exception as exc:
            raise ValueError("Application database URL is invalid") from exc
        target_host = (target.host or "").lower()
        application_host = (application_target.host or "").lower()
        if target_host in LOOPBACK_HOSTS and application_host in LOOPBACK_HOSTS:
            same_host = True
        else:
            same_host = target_host == application_host
        same_target = (
            target.get_backend_name() == application_target.get_backend_name()
            and same_host
            and (target.port or 3306) == (application_target.port or 3306)
            and (target.database or "").lower() == (application_target.database or "").lower()
        )
        if same_target:
            raise ValueError("Migration URL must not match the application database")

    return target


def split_statements(sql: str) -> list[str]:
    """Split simple MySQL migration files without breaking quoted semicolons."""
    result: list[str] = []
    current: list[str] = []
    quote = None
    escaped = False
    i = 0
    while i < len(sql):
        char = sql[i]
        next_char = sql[i + 1] if i + 1 < len(sql) else ""
        if quote is None and char == "-" and next_char == "-":
            while i < len(sql) and sql[i] not in "\r\n":
                i += 1
            continue
        if quote is None and char == "#":
            while i < len(sql) and sql[i] not in "\r\n":
                i += 1
            continue
        if quote:
            current.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ("'", '"', "`"):
            quote = char
            current.append(char)
        elif char == ";":
            statement = "".join(current).strip()
            if statement:
                result.append(statement)
            current = []
        else:
            current.append(char)
        i += 1

    tail = "".join(current).strip()
    if tail:
        result.append(tail)
    return result


def _migration_path(raw_path: str) -> Path:
    path = (ROOT / raw_path).resolve()
    if MIGRATIONS_ROOT.resolve() not in path.parents or path.suffix.lower() != ".sql":
        raise ValueError("SQL file must be inside the migrations directory")
    if not path.is_file():
        raise ValueError("Migration file does not exist")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("migration", help="SQL file under migrations/")
    parser.add_argument(
        "--confirm-isolated",
        action="store_true",
        required=True,
        help="confirm this is a disposable local test/rehearsal database",
    )
    args = parser.parse_args()

    raw_url = os.getenv(ISOLATED_URL_ENV)
    if not raw_url:
        raise SystemExit(f"Set {ISOLATED_URL_ENV}; .env and KEALEX_DATABASE_URL are never used")
    try:
        target = validate_isolated_target(raw_url, os.getenv("KEALEX_DATABASE_URL"))
        migration_path = _migration_path(args.migration)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None

    source = migration_path.read_text(encoding="utf-8-sig")
    engine = create_engine(target, pool_pre_ping=True)
    try:
        # MySQL DDL implicitly commits. A failure may leave some tables behind.
        with engine.connect() as connection:
            for statement in split_statements(source):
                connection.exec_driver_sql(statement)
    except Exception:
        raise SystemExit(
            "Migration failed on the isolated database; MySQL may have committed partial DDL. "
            "Discard and recreate that disposable database before retrying."
        ) from None
    finally:
        engine.dispose()

    print(f"Applied {migration_path.name} to isolated MySQL host={target.host} database={target.database}.")


if __name__ == "__main__":
    main()
