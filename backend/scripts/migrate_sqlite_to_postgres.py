"""Safely migrate a local Saarthi AI SQLite database to an empty PostgreSQL database.

Dry-run is the default. Use --apply only after reviewing the source and target.
The script refuses to write if any target table already contains rows.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

TABLES = (
    "users", "sessions", "password_reset_otps", "login_rate_limits",
    "github_accounts", "learning_sessions", "tutor_history", "tutor_rate_limits",
    "quizzes", "quiz_attempts",
)
COLUMNS = {
    "users": ("id", "name", "email", "password_hash", "created_at"),
    "sessions": ("id", "user_id", "token_hash", "expires_at", "created_at"),
    "password_reset_otps": (
        "email", "otp_salt", "otp_hash", "expires_at", "attempts",
        "last_sent_at", "reset_token_hash", "reset_token_expires_at",
    ),
    "login_rate_limits": ("key_hash", "attempts", "window_started_at", "locked_until"),
    "github_accounts": ("user_id", "github_id", "github_login", "avatar_url", "created_at"),
    "learning_sessions": ("id", "user_id", "minutes", "topic", "created_at"),
    "tutor_history": ("id", "user_id", "question", "answer", "language", "mode", "created_at"),
    "tutor_rate_limits": ("user_id", "requests", "window_started_at"),
    "quizzes": ("id", "user_id", "topic", "language", "questions_json", "created_at"),
    "quiz_attempts": ("id", "quiz_id", "user_id", "answers_json", "score", "total", "created_at"),
}
SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id BIGSERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id),
        token_hash TEXT NOT NULL UNIQUE,
        expires_at BIGINT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS password_reset_otps (
        email TEXT PRIMARY KEY,
        otp_salt TEXT NOT NULL,
        otp_hash TEXT NOT NULL,
        expires_at BIGINT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        last_sent_at BIGINT NOT NULL,
        reset_token_hash TEXT,
        reset_token_expires_at BIGINT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS login_rate_limits (
        key_hash TEXT PRIMARY KEY,
        attempts INTEGER NOT NULL DEFAULT 0,
        window_started_at BIGINT NOT NULL,
        locked_until BIGINT NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS github_accounts (
        user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        github_id BIGINT NOT NULL UNIQUE,
        github_login TEXT NOT NULL,
        avatar_url TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS learning_sessions (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        minutes INTEGER NOT NULL CHECK (minutes BETWEEN 1 AND 180),
        topic TEXT NOT NULL DEFAULT 'General learning',
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tutor_history (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        language TEXT NOT NULL,
        mode TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tutor_rate_limits (
        user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        requests INTEGER NOT NULL DEFAULT 0,
        window_started_at BIGINT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS quizzes (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        topic TEXT NOT NULL,
        language TEXT NOT NULL,
        questions_json TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS quiz_attempts (
        id BIGSERIAL PRIMARY KEY,
        quiz_id BIGINT NOT NULL UNIQUE REFERENCES quizzes(id) ON DELETE CASCADE,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        answers_json TEXT NOT NULL,
        score INTEGER NOT NULL,
        total INTEGER NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
)


def read_sqlite_snapshot(source: Path) -> dict[str, list[tuple]]:
    if not source.is_file():
        raise FileNotFoundError(f"SQLite database not found: {source}")

    snapshot: dict[str, list[tuple]] = {}
    with sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        existing = {
            row["name"]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        missing = set(TABLES[:3]) - existing
        if missing:
            raise RuntimeError(
                "SQLite database is missing required tables: "
                + ", ".join(sorted(missing))
            )

        for table in TABLES:
            if table not in existing:
                snapshot[table] = []
                continue
            columns = ", ".join(COLUMNS[table])
            snapshot[table] = [
                tuple(row)
                for row in db.execute(f"SELECT {columns} FROM {table}").fetchall()
            ]
    return snapshot


def ensure_postgres_schema(connection) -> None:
    for statement in SCHEMA:
        connection.execute(statement)


def existing_public_tables(connection) -> set[str]:
    rows = connection.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public'"
    ).fetchall()
    return {row[0] for row in rows}


def target_row_counts(connection) -> dict[str, int]:
    return {
        table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in TABLES
    }


def insert_snapshot(connection, snapshot: dict[str, list[tuple]]) -> None:
    for table in TABLES:
        columns = COLUMNS[table]
        column_sql = ", ".join(columns)
        placeholders = ", ".join(["%s"] * len(columns))
        rows = snapshot.get(table, [])
        if rows:
            with connection.cursor() as cursor:
                cursor.executemany(
                    f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders})",
                    rows,
                )

    sequence_tables = ("users", "sessions") + tuple(
        table for table in ("learning_sessions", "tutor_history", "quizzes", "quiz_attempts")
        if snapshot.get(table)
    )
    for table in sequence_tables:
        connection.execute(
            f"""
            SELECT setval(
                pg_get_serial_sequence('{table}', 'id'),
                COALESCE(MAX(id), 1),
                MAX(id) IS NOT NULL
            )
            FROM {table}
            """
        )


def migrate(source: Path, database_url: str, apply: bool) -> None:
    snapshot = read_sqlite_snapshot(source)
    source_counts = {table: len(snapshot[table]) for table in TABLES}

    with psycopg.connect(database_url, connect_timeout=10) as connection:
        if apply:
            # Schema creation and data copy stay in the same transaction.
            ensure_postgres_schema(connection)
            destination_counts = target_row_counts(connection)
        else:
            # A dry run must be strictly read-only: never create tables or commit DDL.
            existing = existing_public_tables(connection)
            present = existing.intersection(TABLES)
            if present and present != set(TABLES):
                raise RuntimeError(
                    "Target database has an incomplete Saarthi AI schema. "
                    "No changes were made; inspect it before migrating."
                )
            destination_counts = (
                target_row_counts(connection) if present else {table: 0 for table in TABLES}
            )

        if any(destination_counts.values()):
            raise RuntimeError(
                "Refusing to migrate: target database is not empty. "
                f"Target row counts: {destination_counts}"
            )

        print(f"Source SQLite: {source.resolve()}")
        print(f"Source rows: {source_counts}")
        print(f"Target PostgreSQL rows before migration: {destination_counts}")

        if not apply:
            print("DRY RUN ONLY: no schema or data changes were made.")
            if not existing.intersection(TABLES):
                print("The Saarthi AI schema will be created only when --apply is used.")
            print("Re-run with --apply to perform the migration.")
            return

        insert_snapshot(connection, snapshot)

    print("Migration completed successfully.")
    print(f"Rows copied: {source_counts}")

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=Path(
            os.getenv("DATABASE_PATH", str(ROOT / "backend" / "data" / "users.db"))
        ).expanduser(),
        help="Source SQLite database file (defaults to DATABASE_PATH).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Copy data. Without this flag, the script performs a dry run.",
    )
    args = parser.parse_args()

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        parser.error("DATABASE_URL must be set in the environment or root .env file.")

    migrate(args.source, database_url, args.apply)


if __name__ == "__main__":
    main()
