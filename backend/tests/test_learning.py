from fastapi.testclient import TestClient

from app import main


def _create_account(client, email, name):
    registered = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "LearnPass@123"},
    )
    assert registered.status_code == 201
    logged_in = client.post(
        "/api/auth/login",
        json={"email": email, "password": "LearnPass@123"},
    )
    assert logged_in.status_code == 200
    return logged_in.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_learning_endpoints_require_a_valid_session():
    with TestClient(main.app) as client:
        assert client.get("/api/learning/summary").status_code == 401
        assert client.post(
            "/api/learning/sessions", json={"minutes": 15}
        ).status_code == 401
        assert client.get("/api/tutor/history").status_code == 401
        assert client.post(
            "/api/tutor/chat", json={"message": "Explain gravity"}
        ).status_code == 401


def test_learning_sessions_are_persisted_and_isolated_per_account(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "learning.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    main.initialize_database()

    with TestClient(main.app) as client:
        first_token = _create_account(client, "first.learner@example.com", "First Learner")
        second_token = _create_account(client, "second.learner@example.com", "Second Learner")

        created = client.post(
            "/api/learning/sessions",
            headers=_auth(first_token),
            json={"minutes": 25, "topic": "Algebra"},
        )
        assert created.status_code == 201
        assert created.json()["session"]["minutes"] == 25
        assert created.json()["session"]["topic"] == "Algebra"

        first_summary = client.get(
            "/api/learning/summary", headers=_auth(first_token)
        )
        assert first_summary.status_code == 200
        assert first_summary.json()["user"]["name"] == "First Learner"
        assert first_summary.json()["total_minutes"] == 25
        assert first_summary.json()["sessions_count"] == 1
        assert first_summary.json()["today_minutes"] == 25
        assert first_summary.json()["recent_sessions"][0]["topic"] == "Algebra"

        second_summary = client.get(
            "/api/learning/summary", headers=_auth(second_token)
        )
        assert second_summary.status_code == 200
        assert second_summary.json()["total_minutes"] == 0
        assert second_summary.json()["sessions_count"] == 0

        invalid = client.post(
            "/api/learning/sessions",
            headers=_auth(first_token),
            json={"minutes": 181, "topic": "Invalid duration"},
        )
        assert invalid.status_code == 422


def test_tutor_answers_are_saved_and_history_is_private(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "tutor_history.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_AI", "true")
    main.initialize_database()

    with TestClient(main.app) as client:
        first_token = _create_account(client, "tutor.one@example.com", "Tutor One")
        second_token = _create_account(client, "tutor.two@example.com", "Tutor Two")

        response = client.post(
            "/api/tutor/chat",
            headers=_auth(first_token),
            json={"message": "Explain photosynthesis", "language": "Hindi"},
        )
        assert response.status_code == 200
        assert response.json()["mode"] == "mock"
        assert "photosynthesis" in response.json()["answer"]

        first_history = client.get(
            "/api/tutor/history", headers=_auth(first_token)
        )
        assert first_history.status_code == 200
        assert len(first_history.json()["items"]) == 1
        assert first_history.json()["items"][0]["question"] == "Explain photosynthesis"
        assert first_history.json()["items"][0]["language"] == "Hindi"

        second_history = client.get(
            "/api/tutor/history", headers=_auth(second_token)
        )
        assert second_history.status_code == 200
        assert second_history.json()["items"] == []
