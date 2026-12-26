import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_BACKEND_DIR))

_TEST_DIR = Path(tempfile.mkdtemp(prefix="saarthi_auth_tests_"))
os.environ["DATABASE_PATH"] = str(_TEST_DIR / "test.db")
os.environ["MOCK_AI"] = "true"

from app import main  # noqa: E402


def test_password_reset_revokes_sessions_and_closes_database(monkeypatch):
    delivered = {}

    def fake_send_email(recipient, otp):
        delivered.update(recipient=recipient, otp=otp)

    monkeypatch.setattr(main, "send_password_reset_email", fake_send_email)

    email = "reset.audit@example.com"
    old_password = "OldPass@123"
    new_password = "NewPass@456"

    with TestClient(main.app) as client:
        response = client.post(
            "/api/auth/register",
            json={"name": "Reset Audit", "email": email, "password": old_password},
        )
        assert response.status_code == 201

        response = client.post(
            "/api/auth/login", json={"email": email, "password": old_password}
        )
        assert response.status_code == 200
        old_token = response.json()["access_token"]

        response = client.post(
            "/api/auth/password-reset/request", json={"email": email}
        )
        assert response.status_code == 200
        assert delivered["recipient"] == email
        assert len(delivered["otp"]) == 6

        wrong_otp = "000000" if delivered["otp"] != "000000" else "000001"
        response = client.post(
            "/api/auth/password-reset/verify",
            json={"email": email, "otp": wrong_otp},
        )
        assert response.status_code == 400

        response = client.post(
            "/api/auth/password-reset/verify",
            json={"email": email, "otp": delivered["otp"]},
        )
        assert response.status_code == 200
        reset_token = response.json()["reset_token"]

        response = client.post(
            "/api/auth/password-reset/complete",
            json={
                "email": email,
                "reset_token": reset_token,
                "new_password": new_password,
            },
        )
        assert response.status_code == 200

        response = client.post(
            "/api/auth/login", json={"email": email, "password": old_password}
        )
        assert response.status_code == 401

        response = client.post(
            "/api/auth/login", json={"email": email, "password": new_password}
        )
        assert response.status_code == 200

        response = client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {old_token}"}
        )
        assert response.status_code == 401

        response = client.post(
            "/api/auth/password-reset/complete",
            json={
                "email": email,
                "reset_token": reset_token,
                "new_password": "AnotherPass@789",
            },
        )
        assert response.status_code == 400

    # On Windows, this rename fails if any SQLite connection is still open.
    database_path = Path(main.DB_PATH)
    renamed_path = database_path.with_suffix(".closed-check")
    database_path.replace(renamed_path)
    renamed_path.unlink()
    shutil.rmtree(_TEST_DIR, ignore_errors=True)


def test_password_reset_state_is_saved_before_email_delivery(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "email_failure.db")
    main.initialize_database()

    def fail_to_send_email(recipient, otp):
        raise TimeoutError("Provider response timed out")

    monkeypatch.setattr(main, "send_password_reset_email", fail_to_send_email)

    email = "delivery.audit@example.com"
    with TestClient(main.app) as client:
        response = client.post(
            "/api/auth/register",
            json={"name": "Delivery Audit", "email": email, "password": "AuditPass@123"},
        )
        assert response.status_code == 201

        response = client.post(
            "/api/auth/password-reset/request", json={"email": email}
        )
        assert response.status_code == 503

        with main.get_connection() as connection:
            record = connection.execute(
                "SELECT otp_salt, otp_hash, expires_at, attempts, last_sent_at "
                "FROM password_reset_otps WHERE email = ?",
                (email,),
            ).fetchone()

        assert record is not None
        assert len(record["otp_salt"]) == 32
        assert len(record["otp_hash"]) == 64
        assert record["expires_at"] > record["last_sent_at"]
        assert record["attempts"] == 0

        # A retry is throttled because the provider may have accepted the first email.
        response = client.post(
            "/api/auth/password-reset/request", json={"email": email}
        )
        assert response.status_code == 429


def test_health_endpoint_checks_database_connectivity(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "health.db")
    main.initialize_database()

    with TestClient(main.app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["database"] == "connected"

        def unavailable_database():
            raise RuntimeError("Database connection unavailable")

        monkeypatch.setattr(main, "get_connection", unavailable_database)
        response = client.get("/api/health")
        assert response.status_code == 503
        assert response.json()["detail"] == "Database unavailable."


def test_brevo_email_uses_https_api(monkeypatch):
    import json

    monkeypatch.setenv("BREVO_API_KEY", "test-api-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "verified@example.com")
    captured = {}

    class FakeResponse:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["method"] = request.method
        captured["api_key"] = request.get_header("Api-key")
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse()

    monkeypatch.setattr(main, "urlopen", fake_urlopen)
    main.send_password_reset_email("student@example.com", "123456")

    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["method"] == "POST"
    assert captured["api_key"] == "test-api-key"
    assert captured["timeout"] == 15
    assert captured["payload"]["sender"]["email"] == "verified@example.com"
    assert captured["payload"]["to"] == [{"email": "student@example.com"}]
    assert "123456" in captured["payload"]["textContent"]



def test_password_reset_enforces_five_incorrect_otp_attempts(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "otp_attempts.db")
    main.initialize_database()

    delivered = {}

    def fake_send_email(recipient, otp):
        delivered.update(recipient=recipient, otp=otp)

    monkeypatch.setattr(main, "send_password_reset_email", fake_send_email)
    email = "otp.limit@example.com"

    with TestClient(main.app) as client:
        response = client.post(
            "/api/auth/register",
            json={"name": "OTP Limit", "email": email, "password": "LimitPass@123"},
        )
        assert response.status_code == 201

        response = client.post(
            "/api/auth/password-reset/request", json={"email": email}
        )
        assert response.status_code == 200

        wrong_otp = "000000" if delivered["otp"] != "000000" else "000001"
        for _ in range(5):
            response = client.post(
                "/api/auth/password-reset/verify",
                json={"email": email, "otp": wrong_otp},
            )
            assert response.status_code == 400

        with main.get_connection() as connection:
            record = connection.execute(
                "SELECT attempts FROM password_reset_otps WHERE email = ?",
                (email,),
            ).fetchone()
        assert record["attempts"] == 5

        response = client.post(
            "/api/auth/password-reset/verify",
            json={"email": email, "otp": delivered["otp"]},
        )
        assert response.status_code == 429



def test_postgres_connection_adapter_translates_placeholders_and_closes(monkeypatch):
    executed = {}
    state = {"closed": False}

    class FakeCursor:
        def fetchone(self):
            return {"value": 7}

    class FakePostgresConnection:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def execute(self, query, parameters):
            executed["query"] = query
            executed["parameters"] = parameters
            return FakeCursor()

        def close(self):
            state["closed"] = True

    fake_connection = FakePostgresConnection()

    def fake_connect(url, row_factory, connect_timeout):
        assert url == "postgresql://user:pass@example.test/db"
        assert row_factory is main.dict_row
        assert connect_timeout == 10
        return fake_connection

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@example.test/db")
    monkeypatch.setattr(main.psycopg, "connect", fake_connect)

    with main.get_connection() as connection:
        result = connection.execute("SELECT ? AS value", (7,)).fetchone()
        assert result["value"] == 7
    
    assert executed == {"query": "SELECT %s AS value", "parameters": (7,)}
    assert state["closed"] is True



def test_login_rate_limit_blocks_after_five_failed_attempts(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "login_rate_limit.db")
    main.initialize_database()
    email = "login.limit@example.com"

    with TestClient(main.app) as client:
        response = client.post(
            "/api/auth/register",
            json={"name": "Login Limit", "email": email, "password": "LimitPass@123"},
        )
        assert response.status_code == 201

        for _ in range(5):
            response = client.post(
                "/api/auth/login",
                json={"email": email, "password": "WrongPass@123"},
            )
            assert response.status_code == 401

        response = client.post(
            "/api/auth/login",
            json={"email": email, "password": "LimitPass@123"},
        )
        assert response.status_code == 429



def test_github_oauth_start_sets_http_only_state_cookie_and_pkce(monkeypatch, tmp_path):
    from urllib.parse import parse_qs, urlparse

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "github_oauth_start.db")
    main.initialize_database()
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv(
        "GITHUB_REDIRECT_URI",
        "http://127.0.0.1:8000/api/auth/github/callback",
    )
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:4200")

    with TestClient(main.app) as client:
        response = client.get(
            "/api/auth/github/start?mode=register",
            follow_redirects=False,
        )

    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    params = parse_qs(location.query)
    assert location.netloc == "github.com"
    assert params["client_id"] == ["test-client-id"]
    assert params["code_challenge_method"] == ["S256"]
    assert len(params["code_challenge"][0]) == 43
    assert len(params["state"][0]) >= 40
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "path=/api/auth/github" in cookie


def test_github_oauth_callback_and_exchange_create_one_time_saarthi_session(monkeypatch, tmp_path):
    from urllib.parse import parse_qs, urlparse

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "github_oauth.db")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv(
        "GITHUB_REDIRECT_URI",
        "http://127.0.0.1:8000/api/auth/github/callback",
    )
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:4200")
    main.initialize_database()

    state = "test-state-value-with-sufficient-entropy-123456"
    verifier = "test-pkce-verifier-value"
    state_hash = main.hashlib.sha256(state.encode("ascii")).hexdigest()
    with main.get_connection() as connection:
        connection.execute(
            "INSERT INTO oauth_states (state_hash, code_verifier, intent, expires_at) VALUES (?, ?, ?, ?)",
            (state_hash, verifier, "register", int(main.time.time()) + 600),
        )

    calls = []

    def fake_github_request(url, *, method="GET", data=None, headers=None):
        calls.append((url, method, data, headers))
        if "access_token" in url:
            from urllib.parse import parse_qs
            token_request = parse_qs(data.decode("ascii"))
            assert token_request["code_verifier"] == [verifier]
            return {"access_token": "github-temporary-token"}
        if url.endswith("/user"):
            assert headers["Authorization"] == "Bearer github-temporary-token"
            return {
                "id": 987654,
                "login": "saarthi-test",
                "name": "Saarthi Test",
                "avatar_url": "https://avatars.githubusercontent.com/u/987654",
            }
        if url.endswith("/user/emails"):
            return [{
                "email": "github.test@example.com",
                "primary": True,
                "verified": True,
            }]
        raise AssertionError(f"Unexpected GitHub endpoint: {url}")

    monkeypatch.setattr(main, "_github_json_request", fake_github_request)

    with TestClient(main.app) as client:
        client.cookies.set(
            "saarthi_oauth_state",
            state,
            path="/api/auth/github",
        )
        callback = client.get(
            "/api/auth/github/callback",
            params={"code": "github-one-time-code", "state": state},
            follow_redirects=False,
        )
        assert callback.status_code == 303
        callback_url = urlparse(callback.headers["location"])
        assert callback_url.path == "/auth/callback"
        exchange_code = parse_qs(callback_url.query)["code"][0]
        assert "github-temporary-token" not in callback.headers["location"]

        exchange = client.post(
            "/api/auth/github/exchange",
            json={"code": exchange_code},
        )
        assert exchange.status_code == 200
        payload = exchange.json()
        assert payload["user"]["email"] == "github.test@example.com"
        assert "github-temporary-token" not in exchange.text

        replay = client.post(
            "/api/auth/github/exchange",
            json={"code": exchange_code},
        )
        assert replay.status_code == 400

        current_user = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {payload['access_token']}"},
        )
        assert current_user.status_code == 200
        assert current_user.json()["user"]["email"] == "github.test@example.com"

    with main.get_connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM github_accounts").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM oauth_states").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM oauth_login_codes").fetchone()[0] == 0


def test_github_login_intent_does_not_register_unknown_user(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "github_login_only.db")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv(
        "GITHUB_REDIRECT_URI",
        "http://127.0.0.1:8000/api/auth/github/callback",
    )
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:4200")
    main.initialize_database()

    state = "login-intent-state-value-with-enough-entropy-123"
    state_hash = main.hashlib.sha256(state.encode("ascii")).hexdigest()
    with main.get_connection() as connection:
        connection.execute(
            "INSERT INTO oauth_states (state_hash, code_verifier, intent, expires_at) VALUES (?, ?, ?, ?)",
            (state_hash, "pkce-verifier", "login", int(main.time.time()) + 600),
        )

    def fake_github_request(url, *, method="GET", data=None, headers=None):
        if "access_token" in url:
            return {"access_token": "temporary-token"}
        if url.endswith("/user"):
            return {"id": 987655, "login": "unknown-user", "name": "Unknown User"}
        return [{
            "email": "unknown.github@example.com",
            "primary": True,
            "verified": True,
        }]

    monkeypatch.setattr(main, "_github_json_request", fake_github_request)

    with TestClient(main.app) as client:
        client.cookies.set("saarthi_oauth_state", state, path="/api/auth/github")
        response = client.get(
            "/api/auth/github/callback",
            params={"code": "github-code", "state": state},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert "oauth_error=github_auth_failed" in response.headers["location"]

    with main.get_connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM github_accounts").fetchone()[0] == 0



def test_production_github_oauth_requires_persistent_postgres(monkeypatch):
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv(
        "GITHUB_REDIRECT_URI",
        "https://api.example.com/api/auth/github/callback",
    )
    monkeypatch.setenv("FRONTEND_URL", "https://app.example.com")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with TestClient(main.app) as client:
        response = client.get(
            "/api/auth/github/start?mode=register",
            follow_redirects=False,
        )

    assert response.status_code == 503
    assert "persistent PostgreSQL" in response.json()["detail"]
