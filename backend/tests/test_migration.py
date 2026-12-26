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
            CREATE TABLE github_accounts (
                user_id INTEGER PRIMARY KEY,
                github_id INTEGER NOT NULL UNIQUE,
                github_login TEXT NOT NULL,
                avatar_url TEXT,
                created_at TEXT NOT NULL
            );
            INSERT INTO users VALUES
                (7, 'Test User', 'test@example.com', 'password-hash', '2026-12-26 10:00:00');
            INSERT INTO sessions VALUES
                (9, 7, 'session-hash', 2000000000, '2026-12-26 10:01:00');
            INSERT INTO password_reset_otps VALUES
                ('test@example.com', 'salt', 'otp-hash', 2000000000, 2, 1900000000, 'reset-hash', 2000000000);
            INSERT INTO github_accounts VALUES
                (7, 123456, 'test-user', 'https://avatars.githubusercontent.com/u/123456', '2026-12-26 10:02:00');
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
    assert snapshot["github_accounts"] == [
        (7, 123456, "test-user", "https://avatars.githubusercontent.com/u/123456", "2026-12-26 10:02:00")
    ]



def test_insert_snapshot_uses_psycopg_cursor_executemany():
    from scripts.migrate_sqlite_to_postgres import insert_snapshot

    calls = {"batches": [], "sequences": []}

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def executemany(self, query, rows):
            calls["batches"].append((query, rows))

    class FakeConnection:
        def cursor(self):
            return FakeCursor()

        def execute(self, query):
            calls["sequences"].append(query)

    snapshot = {
        "users": [(1, "User", "user@example.com", "hash", "2026-12-26 10:00:00")],
        "sessions": [(2, 1, "token-hash", 2000000000, "2026-12-26 10:01:00")],
        "password_reset_otps": [],
        "login_rate_limits": [],
        "github_accounts": [],
    }

    insert_snapshot(FakeConnection(), snapshot)

    assert len(calls["batches"]) == 2
    assert "INSERT INTO users" in calls["batches"][0][0]
    assert "INSERT INTO sessions" in calls["batches"][1][0]
    assert len(calls["sequences"]) == 2



def test_insert_snapshot_includes_learning_records():
    from scripts.migrate_sqlite_to_postgres import insert_snapshot

    batches = []
    sequences = []

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def executemany(self, query, rows):
            batches.append((query, rows))

    class FakeConnection:
        def cursor(self):
            return FakeCursor()

        def execute(self, query):
            sequences.append(query)

    snapshot = {
        "users": [(4, "Learner", "learner@example.com", "hash", "2026-12-26 10:00:00")],
        "sessions": [],
        "password_reset_otps": [],
        "login_rate_limits": [],
        "github_accounts": [],
        "learning_sessions": [(1, 4, 20, "Science", "2026-12-26 10:10:00")],
        "tutor_history": [(1, 4, "Explain light", "Light is...", "English", "mock", "2026-12-26 10:11:00")],
        "tutor_rate_limits": [(4, 3, 1900000000)],
    }

    insert_snapshot(FakeConnection(), snapshot)

    sql = [query for query, _ in batches]
    assert any("INSERT INTO learning_sessions" in query for query in sql)
    assert any("INSERT INTO tutor_history" in query for query in sql)
    assert any("INSERT INTO tutor_rate_limits" in query for query in sql)
    assert len(sequences) == 4



def test_insert_snapshot_preserves_quiz_records_and_sequences():
    from scripts.migrate_sqlite_to_postgres import insert_snapshot

    batches = []
    sequences = []

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def executemany(self, query, rows):
            batches.append((query, rows))

    class FakeConnection:
        def cursor(self):
            return FakeCursor()

        def execute(self, query):
            sequences.append(query)

    snapshot = {
        "users": [(8, "Quiz User", "quiz@example.com", "hash", "2026-12-26 10:00:00")],
        "sessions": [],
        "password_reset_otps": [],
        "login_rate_limits": [],
        "github_accounts": [],
        "learning_sessions": [],
        "tutor_history": [],
        "tutor_rate_limits": [],
        "quizzes": [(12, 8, "Java", "English", "[]", "2026-12-26 10:10:00")],
        "quiz_attempts": [(14, 12, 8, "[0,1,2,3,0]", 4, 5, "2026-12-26 10:12:00")],
    }

    insert_snapshot(FakeConnection(), snapshot)

    sql = [query for query, _ in batches]
    assert any("INSERT INTO quizzes" in query for query in sql)
    assert any("INSERT INTO quiz_attempts" in query for query in sql)
    assert any("quizzes" in query for query in sequences)
    assert any("quiz_attempts" in query for query in sequences)



def test_migration_dry_run_does_not_create_schema_or_write_data(monkeypatch, capsys):
    from scripts import migrate_sqlite_to_postgres as migration

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def execute(self, query):
            normalized = query.strip().upper()
            assert not normalized.startswith("CREATE ")
            assert not normalized.startswith("INSERT ")
            assert "SETVAL" not in normalized
            if "INFORMATION_SCHEMA.TABLES" in normalized:
                class Result:
                    def fetchall(self):
                        return []
                return Result()
            raise AssertionError(f"Unexpected SQL during dry run: {query}")

    class FakePsycopg:
        @staticmethod
        def connect(*args, **kwargs):
            return FakeConnection()

    monkeypatch.setattr(migration, "read_sqlite_snapshot", lambda source: {
        table: [] for table in migration.TABLES
    })
    monkeypatch.setattr(migration, "psycopg", FakePsycopg)

    migration.migrate(Path("source.db"), "postgresql://unused", apply=False)

    output = capsys.readouterr().out
    assert "DRY RUN ONLY: no schema or data changes were made." in output
    assert "schema will be created only when --apply is used" in output
