import sqlite3
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_BACKEND_DIR))

from scripts.migrate_sqlite_to_postgres import read_sqlite_snapshot


def test_read_sqlite_snapshot_preserves_authentication_records(tmp_path):
    database = tmp_path / "source.db"
    with sqlite3.connect(database) as connection:
        connection.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE sessions (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE password_reset_otps (
                email TEXT PRIMARY KEY,
                otp_salt TEXT NOT NULL,
                otp_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL,
                last_sent_at INTEGER NOT NULL,
                reset_token_hash TEXT,
                reset_token_expires_at INTEGER
            );
            INSERT INTO users VALUES
                (7, 'Test User', 'test@example.com', 'password-hash', '2026-12-26 10:00:00');
            INSERT INTO sessions VALUES
                (9, 7, 'session-hash', 2000000000, '2026-12-26 10:01:00');
            INSERT INTO password_reset_otps VALUES
                ('test@example.com', 'salt', 'otp-hash', 2000000000, 2, 1900000000, 'reset-hash', 2000000000);
            """
        )

    snapshot = read_sqlite_snapshot(database)

    assert snapshot["users"] == [
        (7, "Test User", "test@example.com", "password-hash", "2026-12-26 10:00:00")
    ]
    assert snapshot["sessions"] == [
        (9, 7, "session-hash", 2000000000, "2026-12-26 10:01:00")
    ]
    assert snapshot["password_reset_otps"] == [
        ("test@example.com", "salt", "otp-hash", 2000000000, 2, 1900000000, "reset-hash", 2000000000)
    ]
