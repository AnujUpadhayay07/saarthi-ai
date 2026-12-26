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



def test_tutor_uses_recent_private_context_for_sarvam_calls(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "tutor_context.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_AI", "false")
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setenv("SARVAM_CHAT_MODEL", "sarvam-105b-conversations")
    main.initialize_database()
    captured = []

    class FakeSarvam:
        def __init__(self, api_subscription_key):
            assert api_subscription_key == "test-key"
            self.chat = SimpleNamespace(completions_v2=self.complete)

        def complete(self, **kwargs):
            captured.append(kwargs)
            answer = f"Test answer {len(captured)}"
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=answer))]
            )

    monkeypatch.setattr(main, "SarvamAI", FakeSarvam)

    with TestClient(main.app) as client:
        token = _create_account(client, "context.learner@example.com", "Context Learner")
        first = client.post(
            "/api/tutor/chat",
            headers=_auth(token),
            json={"message": "Explain gravity", "language": "English"},
        )
        second = client.post(
            "/api/tutor/chat",
            headers=_auth(token),
            json={"message": "Give me an example", "language": "English"},
        )

    assert first.status_code == 200
    assert first.json()["mode"] == "sarvam"
    assert second.status_code == 200
    assert len(captured) == 2
    assert captured[0]["model"] == "sarvam-105b-conversations"
    second_messages = captured[1]["messages"]
    assert {"role": "user", "content": "Explain gravity"} in second_messages
    assert {"role": "assistant", "content": "Test answer 1"} in second_messages
    assert second_messages[-1] == {"role": "user", "content": "Give me an example"}


def test_tutor_hourly_limit_prevents_unbounded_api_usage(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "tutor_rate_limit.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_AI", "true")
    main.initialize_database()

    with TestClient(main.app) as client:
        token = _create_account(client, "rate.learner@example.com", "Rate Learner")
        for index in range(20):
            response = client.post(
                "/api/tutor/chat",
                headers=_auth(token),
                json={"message": f"Question number {index + 1}"},
            )
            assert response.status_code == 200

        blocked = client.post(
            "/api/tutor/chat",
            headers=_auth(token),
            json={"message": "One more question"},
        )
        assert blocked.status_code == 429



def test_voice_endpoints_require_authentication():
    with TestClient(main.app) as client:
        assert client.post(
            "/api/tutor/voice/speak",
            json={"text": "Hello there", "language": "English"},
        ).status_code == 401
        assert client.post(
            "/api/tutor/voice/transcribe",
            content=b"audio",
            headers={"Content-Type": "audio/webm"},
        ).status_code == 401


def test_voice_endpoints_stay_disabled_without_explicit_opt_in(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "voice_safe.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_VOICE", "true")
    main.initialize_database()

    with TestClient(main.app) as client:
        token = _create_account(client, "voice.safe@example.com", "Voice Safe")
        speak = client.post(
            "/api/tutor/voice/speak",
            headers=_auth(token),
            json={"text": "Hello there", "language": "English"},
        )
        transcribe = client.post(
            "/api/tutor/voice/transcribe?language=English",
            headers={**_auth(token), "Content-Type": "audio/webm"},
            content=b"test-audio",
        )
        assert speak.status_code == 503
        assert transcribe.status_code == 503
        assert "MOCK_VOICE=false" in speak.json()["detail"]


def test_saaras_and_bulbul_voice_apis_use_mocked_sdk_without_network(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "voice_sdk.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_VOICE", "false")
    monkeypatch.setenv("SARVAM_API_KEY", "voice-test-key")
    monkeypatch.setenv("SARVAM_TTS_MODEL", "bulbul:v3")
    monkeypatch.setenv("SARVAM_TTS_SPEAKER", "shubh")
    main.initialize_database()
    captured = {"stt": None, "tts": None}

    class FakeSarvam:
        def __init__(self, api_subscription_key):
            assert api_subscription_key == "voice-test-key"
            self.speech_to_text = SimpleNamespace(transcribe=self.transcribe)
            self.text_to_speech = SimpleNamespace(convert=self.convert)

        def transcribe(self, **kwargs):
            captured["stt"] = {
                "model": kwargs["model"],
                "mode": kwargs["mode"],
                "language_code": kwargs["language_code"],
                "file": kwargs["file"].read(),
            }
            return SimpleNamespace(transcript="मुझे photosynthesis समझाइए।", language_code="hi-IN")

        def convert(self, **kwargs):
            captured["tts"] = kwargs
            return SimpleNamespace(audios=["YXVkaW8tYnl0ZXM="])

    monkeypatch.setattr(main, "SarvamAI", FakeSarvam)

    with TestClient(main.app) as client:
        token = _create_account(client, "voice.sdk@example.com", "Voice SDK")
        headers = {**_auth(token), "Content-Type": "audio/webm"}
        stt = client.post(
            "/api/tutor/voice/transcribe?language=Hindi",
            headers=headers,
            content=b"fake-webm-audio",
        )
        tts = client.post(
            "/api/tutor/voice/speak",
            headers=_auth(token),
            json={"text": "नमस्ते, आज हम प्रकाश संश्लेषण सीखेंगे।", "language": "Hindi"},
        )

    assert stt.status_code == 200
    assert stt.json()["transcript"] == "मुझे photosynthesis समझाइए।"
    assert captured["stt"] == {
        "model": "saaras:v4",
        "mode": "codemix",
        "language_code": "hi-IN",
        "file": b"fake-webm-audio",
    }
    assert tts.status_code == 200
    assert tts.json()["audio_base64"] == "YXVkaW8tYnl0ZXM="
    assert captured["tts"]["model"] == "bulbul:v3"
    assert captured["tts"]["speaker"] == "shubh"
    assert captured["tts"]["language_code"] == "hi-IN"
    assert captured["tts"]["output_audio_codec"] == "mp3"


def test_saaras_rejects_unsupported_audio_content_type(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "voice_type.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_VOICE", "false")
    monkeypatch.setenv("SARVAM_API_KEY", "voice-test-key")
    main.initialize_database()

    with TestClient(main.app) as client:
        token = _create_account(client, "voice.type@example.com", "Voice Type")
        response = client.post(
            "/api/tutor/voice/transcribe",
            headers={**_auth(token), "Content-Type": "text/plain"},
            content=b"not audio",
        )

    assert response.status_code == 415



def test_mayura_translation_requires_auth_and_explicit_opt_in(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "mayura_safe.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_TRANSLATION", "true")
    main.initialize_database()

    with TestClient(main.app) as client:
        unauthenticated = client.post(
            "/api/tutor/translate",
            json={"text": "Hello, how are you?", "target_language": "Hindi"},
        )
        assert unauthenticated.status_code == 401

        token = _create_account(client, "mayura.safe@example.com", "Mayura Safe")
        disabled = client.post(
            "/api/tutor/translate",
            headers=_auth(token),
            json={"text": "Hello, how are you?", "target_language": "Hindi"},
        )
        assert disabled.status_code == 503
        assert "MOCK_TRANSLATION=false" in disabled.json()["detail"]


def test_mayura_translation_chunks_long_answers_and_uses_mocked_sdk(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "mayura_sdk.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_TRANSLATION", "false")
    monkeypatch.setenv("SARVAM_API_KEY", "mayura-test-key")
    main.initialize_database()
    calls = []

    class FakeSarvam:
        def __init__(self, api_subscription_key):
            assert api_subscription_key == "mayura-test-key"
            self.text = SimpleNamespace(translate=self.translate)

        def translate(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                translated_text=f"अनुवाद {len(calls)}",
                source_language_code="en-IN",
            )

    monkeypatch.setattr(main, "SarvamAI", FakeSarvam)
    long_answer = " ".join(["learning"] * 150)

    with TestClient(main.app) as client:
        token = _create_account(client, "mayura.sdk@example.com", "Mayura SDK")
        response = client.post(
            "/api/tutor/translate",
            headers=_auth(token),
            json={"text": long_answer, "target_language": "Hindi"},
        )

    assert response.status_code == 200
    assert response.json()["translated_text"] == "अनुवाद 1 अनुवाद 2"
    assert response.json()["model"] == "mayura:v1"
    assert response.json()["source_language_code"] == "en-IN"
    assert len(calls) == 2
    assert all(len(call["input"]) <= 1000 for call in calls)
    assert all(call["source_language_code"] == "auto" for call in calls)
    assert all(call["target_language_code"] == "hi-IN" for call in calls)
    assert all(call["mode"] == "modern-colloquial" for call in calls)
    assert all(call["output_script"] == "fully-native" for call in calls)



def test_quiz_endpoints_require_authentication():
    with TestClient(main.app) as client:
        assert client.post(
            "/api/quizzes/generate",
            json={"topic": "Photosynthesis"},
        ).status_code == 401
        assert client.post(
            "/api/quizzes/1/submit",
            json={"answers": [0, 1, 2, 3, 0, 1, 2, 1, 0, 0], "elapsed_seconds": 30},
        ).status_code == 401
        assert client.get("/api/quizzes/recent").status_code == 401


def test_mock_quiz_generation_scoring_and_single_submission(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "quizzes.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_QUIZ", "true")
    main.initialize_database()

    with TestClient(main.app) as client:
        token = _create_account(client, "quiz.owner@example.com", "Quiz Owner")
        headers = _auth(token)
        generated = client.post(
            "/api/quizzes/generate",
            headers=headers,
            json={"topic": "Photosynthesis", "language": "Hindi", "difficulty": "easy"},
        )
        assert generated.status_code == 201
        payload = generated.json()
        quiz_id = payload["quiz"]["id"]
        assert len(payload["questions"]) == 10
        assert all(len(item["options"]) == 4 for item in payload["questions"])
        assert all("correct_index" not in item for item in payload["questions"])
        assert payload["mode"] == "mock"

        submitted = client.post(
            f"/api/quizzes/{quiz_id}/submit",
            headers=headers,
            json={"answers": [0, 1, 2, 1, 0, 0, 1, 2, 1, 0], "elapsed_seconds": 30},
        )
        assert submitted.status_code == 200
        result = submitted.json()
        assert result["attempt"]["score"] == 10
        assert result["attempt"]["total"] == 10
        assert len(result["results"]) == 10
        assert all(item["correct"] for item in result["results"])

        repeated = client.post(
            f"/api/quizzes/{quiz_id}/submit",
            headers=headers,
            json={"answers": [0, 1, 2, 1, 0]},
        )
        assert repeated.status_code == 409

        recent = client.get("/api/quizzes/recent", headers=headers)
        assert recent.status_code == 200
        assert len(recent.json()["items"]) == 1
        assert recent.json()["items"][0]["score"] == 10


def test_quizzes_are_isolated_between_accounts(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "quiz_isolation.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_QUIZ", "true")
    main.initialize_database()

    with TestClient(main.app) as client:
        owner = _create_account(client, "quiz.owner2@example.com", "Quiz Owner")
        other = _create_account(client, "quiz.other@example.com", "Quiz Other")
        generated = client.post(
            "/api/quizzes/generate",
            headers=_auth(owner),
            json={"topic": "Algebra"},
        )
        quiz_id = generated.json()["quiz"]["id"]

        forbidden = client.post(
            f"/api/quizzes/{quiz_id}/submit",
            headers=_auth(other),
            json={"answers": [0, 1, 2, 1, 0]},
        )
        assert forbidden.status_code == 404
        assert client.get("/api/quizzes/recent", headers=_auth(other)).json()["items"] == []


def test_quiz_generation_requires_explicit_opt_in_and_valid_difficulty(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "quiz_opt_in.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_QUIZ", "false")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    main.initialize_database()

    with TestClient(main.app) as client:
        token = _create_account(client, "quiz.optin@example.com", "Quiz Optin")
        headers = _auth(token)
        invalid = client.post(
            "/api/quizzes/generate",
            headers=headers,
            json={"topic": "Algebra", "difficulty": "impossible"},
        )
        assert invalid.status_code == 422

        unconfigured = client.post(
            "/api/quizzes/generate",
            headers=headers,
            json={"topic": "Algebra"},
        )
        assert unconfigured.status_code == 503



def test_sarvam_quiz_generation_validates_and_hides_answer_key(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "quiz_sarvam.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_QUIZ", "false")
    monkeypatch.setenv("SARVAM_API_KEY", "quiz-test-key")
    main.initialize_database()
    generated_questions = [
        {
            "question": f"Question {index} about Java?",
            "options": ["Option A", "Option B", "Option C", "Option D"],
            "correct_index": index % 4,
            "explanation": f"Explanation for question {index}.",
        }
        for index in range(10)
    ]
    captured = {}

    class FakeSarvam:
        def __init__(self, api_subscription_key):
            assert api_subscription_key == "quiz-test-key"
            self.chat = SimpleNamespace(completions_v2=self.complete)

        def complete(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(
                    content=json.dumps({"questions": generated_questions})
                ))]
            )

    monkeypatch.setattr(main, "SarvamAI", FakeSarvam)

    with TestClient(main.app) as client:
        token = _create_account(client, "quiz.sarvam@example.com", "Quiz Sarvam")
        response = client.post(
            "/api/quizzes/generate",
            headers=_auth(token),
            json={"topic": "Java collections", "language": "English", "difficulty": "hard"},
        )

    assert response.status_code == 201
    assert response.json()["mode"] == "sarvam"
    assert len(response.json()["questions"]) == 10
    assert all("correct_index" not in item for item in response.json()["questions"])
    assert captured["model"] == "sarvam-105b-conversations"
    assert captured["max_tokens"] == 3000


def test_sarvam_quiz_rejects_invalid_model_output(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "quiz_invalid.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MOCK_QUIZ", "false")
    monkeypatch.setenv("SARVAM_API_KEY", "quiz-test-key")
    main.initialize_database()

    class FakeSarvam:
        def __init__(self, api_subscription_key):
            self.chat = SimpleNamespace(completions_v2=self.complete)

        def complete(self, **kwargs):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content='{"questions":[{"question":"Bad","options":["A"],"correct_index":9,"explanation":"No"}]}'
            ))])

    monkeypatch.setattr(main, "SarvamAI", FakeSarvam)

    with TestClient(main.app) as client:
        token = _create_account(client, "quiz.invalid@example.com", "Quiz Invalid")
        response = client.post(
            "/api/quizzes/generate",
            headers=_auth(token),
            json={"topic": "Algebra"},
        )

    assert response.status_code == 502
