import os
import re
import base64
import sqlite3
import psycopg
from psycopg.rows import dict_row
import secrets
import hashlib
import hmac
import json
import time
import smtplib
import io
import textwrap
from contextlib import contextmanager
from email.message import EmailMessage
from urllib.request import Request as URLRequest, urlopen
from urllib.parse import urlencode, urlsplit
from pathlib import Path
from datetime import date as calendar_date

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header, Request as APIRequest
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sarvamai import SarvamAI

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

app = FastAPI(title="Saarthi AI API", version="1.1.0")

_default_origins = "http://localhost:4200,http://127.0.0.1:4200"
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", _default_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

DB_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).resolve().parents[1] / "data" / "users.db"),
    )
).expanduser()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


class PostgresConnectionAdapter:
    """Keep the existing qmark SQL compatible with psycopg 3."""

    def __init__(self, connection):
        self._connection = connection

    def execute(self, query, parameters=()):
        return self._connection.execute(query.replace("?", "%s"), parameters)


@contextmanager
def get_connection():
    """Yield a database connection and always close it after the transaction."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        connection = psycopg.connect(
            database_url,
            row_factory=dict_row,
            connect_timeout=10,
        )
        try:
            with connection:
                yield PostgresConnectionAdapter(connection)
        finally:
            connection.close()
        return

    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    use_postgres = bool(os.getenv("DATABASE_URL", "").strip())
    if use_postgres:
        statements = (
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
            """
            CREATE TABLE IF NOT EXISTS oauth_states (
                state_hash TEXT PRIMARY KEY,
                code_verifier TEXT NOT NULL,
                intent TEXT NOT NULL,
                expires_at BIGINT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS oauth_login_codes (
                code_hash TEXT PRIMARY KEY,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at BIGINT NOT NULL
            )
            """,
        )
    else:
        statements = (
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS password_reset_otps (
                email TEXT PRIMARY KEY COLLATE NOCASE,
                otp_salt TEXT NOT NULL,
                otp_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                last_sent_at INTEGER NOT NULL,
                reset_token_hash TEXT,
                reset_token_expires_at INTEGER
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS login_rate_limits (
                key_hash TEXT PRIMARY KEY,
                attempts INTEGER NOT NULL DEFAULT 0,
                window_started_at INTEGER NOT NULL,
                locked_until INTEGER NOT NULL DEFAULT 0
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS github_accounts (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                github_id INTEGER NOT NULL UNIQUE,
                github_login TEXT NOT NULL,
                avatar_url TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS learning_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                minutes INTEGER NOT NULL CHECK (minutes BETWEEN 1 AND 180),
                topic TEXT NOT NULL DEFAULT 'General learning',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS tutor_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                language TEXT NOT NULL,
                mode TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS tutor_rate_limits (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                requests INTEGER NOT NULL DEFAULT 0,
                window_started_at INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                topic TEXT NOT NULL,
                language TEXT NOT NULL,
                questions_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL UNIQUE REFERENCES quizzes(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                answers_json TEXT NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS oauth_states (
                state_hash TEXT PRIMARY KEY,
                code_verifier TEXT NOT NULL,
                intent TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS oauth_login_codes (
                code_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            )
            """,
        )

    with get_connection() as connection:
        for statement in statements:
            connection.execute(statement)
        if use_postgres:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS quiz_details (
                    quiz_id BIGINT PRIMARY KEY REFERENCES quizzes(id) ON DELETE CASCADE,
                    audience TEXT NOT NULL,
                    grade_level TEXT NOT NULL DEFAULT '',
                    exam TEXT NOT NULL DEFAULT '',
                    subject TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    question_count INTEGER NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    marks_correct INTEGER NOT NULL,
                    marks_incorrect INTEGER NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS quiz_attempt_details (
                    attempt_id BIGINT PRIMARY KEY REFERENCES quiz_attempts(id) ON DELETE CASCADE,
                    elapsed_seconds INTEGER NOT NULL,
                    attempted_count INTEGER NOT NULL,
                    correct_count INTEGER NOT NULL,
                    wrong_count INTEGER NOT NULL,
                    unanswered_count INTEGER NOT NULL,
                    awarded_score INTEGER NOT NULL
                )
            """)
        else:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS quiz_details (
                    quiz_id INTEGER PRIMARY KEY REFERENCES quizzes(id) ON DELETE CASCADE,
                    audience TEXT NOT NULL,
                    grade_level TEXT NOT NULL DEFAULT '',
                    exam TEXT NOT NULL DEFAULT '',
                    subject TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    question_count INTEGER NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    marks_correct INTEGER NOT NULL,
                    marks_incorrect INTEGER NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS quiz_attempt_details (
                    attempt_id INTEGER PRIMARY KEY REFERENCES quiz_attempts(id) ON DELETE CASCADE,
                    elapsed_seconds INTEGER NOT NULL,
                    attempted_count INTEGER NOT NULL,
                    correct_count INTEGER NOT NULL,
                    wrong_count INTEGER NOT NULL,
                    unanswered_count INTEGER NOT NULL,
                    awarded_score INTEGER NOT NULL
                )
            """)


initialize_database()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    iterations = 600000
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def hash_otp(otp: str, salt: bytes) -> str:
    """Slow down offline guessing of the six-digit reset code."""
    return hashlib.pbkdf2_hmac(
        "sha256", otp.encode("ascii"), salt, 300000
    ).hex()


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = stored_hash.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        calculated = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(calculated.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=15)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Please enter your full name.")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Please enter a valid email address.")
        return value


    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        if len(value) < 8 or len(value) > 15:
            raise ValueError("Password must be between 8 and 15 characters.")
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must contain an uppercase letter.")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must contain a lowercase letter.")
        if not re.search(r"[0-9]", value):
            raise ValueError("Password must contain a number.")
        if not re.search(r"[^A-Za-z0-9]", value):
            raise ValueError("Password must contain a special character.")
        return value

class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Please enter a valid email address.")
        return value


class VerifyOtpRequest(PasswordResetRequest):
    otp: str = Field(min_length=6, max_length=6)

    @field_validator("otp")
    @classmethod
    def clean_otp(cls, value):
        if not value.isdigit():
            raise ValueError("OTP must contain six digits.")
        return value


class CompletePasswordResetRequest(PasswordResetRequest):
    reset_token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=15)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value):
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must contain an uppercase letter.")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must contain a lowercase letter.")
        if not re.search(r"[0-9]", value):
            raise ValueError("Password must contain a number.")
        if not re.search(r"[^A-Za-z0-9]", value):
            raise ValueError("Password must contain a special character.")
        return value



class TutorRequest(BaseModel):
    message: str = Field(min_length=2, max_length=2000)
    language: str = "English"


class LearningSessionRequest(BaseModel):
    minutes: int = Field(ge=1, le=180)
    topic: str = Field(default="General learning", min_length=1, max_length=80)


class QuizGenerateRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=100)
    audience: str = "school"
    grade_level: str = ""
    exam: str = ""
    subject: str = Field(default="General", min_length=2, max_length=80)
    language: str = "English"
    difficulty: str = "medium"
    question_count: int = Field(default=10, ge=10, le=50)
    duration_minutes: int = Field(default=10, ge=1, le=180)

    @field_validator("topic")
    @classmethod
    def clean_topic(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a topic with at least two characters.")
        return value

    @field_validator("language")
    @classmethod
    def valid_language(cls, value):
        if value not in {"English", "Hindi", "Bengali", "Tamil", "Telugu", "Marathi"}:
            raise ValueError("Unsupported quiz language.")
        return value

    @field_validator("audience")
    @classmethod
    def valid_audience(cls, value):
        if value not in {"school", "college", "competitive", "skills"}:
            raise ValueError("Choose school, college, competitive or skills.")
        return value

    @field_validator("difficulty")
    @classmethod
    def valid_difficulty(cls, value):
        if value not in {"easy", "medium", "hard"}:
            raise ValueError("Choose easy, medium or hard difficulty.")
        return value

    @field_validator("subject")
    @classmethod
    def clean_subject(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Choose a subject.")
        return value

    @field_validator("exam")
    @classmethod
    def clean_exam(cls, value):
        return value.strip()[:80]


class QuizSubmitRequest(BaseModel):
    answers: list[int | None] = Field(min_length=10, max_length=50)
    elapsed_seconds: int = Field(ge=0, le=10800)

    @field_validator("answers")
    @classmethod
    def valid_answers(cls, value):
        if any(answer is not None and answer not in range(4) for answer in value):
            raise ValueError("Each answer must be an option from 0 to 3.")
        return value


class TutorVoiceRequest(BaseModel):
    text: str = Field(min_length=2, max_length=2500)
    language: str = "English"


class TutorTranslationRequest(BaseModel):
    text: str = Field(min_length=2, max_length=2500)
    target_language: str = "Hindi"


class TutorResponse(BaseModel):
    answer: str
    mode: str



class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=15)

    @field_validator("email")
    @classmethod
    def validate_login_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Please enter a valid email address.")
        return value


class GithubCodeExchangeRequest(BaseModel):
    code: str = Field(min_length=30, max_length=200)

    @field_validator("code")
    @classmethod
    def validate_exchange_code(cls, value):
        if not value.isascii() or not re.fullmatch(r"[A-Za-z0-9_-]{30,200}", value):
            raise ValueError("Invalid sign-in code.")
        return value


@app.get("/")
def root():
    return {"status": "ok", "service": "Saarthi AI API", "docs": "/docs"}


@app.get("/api/health")
def health():
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable.")

    return {
        "status": "healthy",
        "project": "Saarthi AI",
        "database": "connected",
    }


@app.post("/api/auth/register", status_code=201)
def register(request: RegisterRequest):
    password_hash = hash_password(request.password)

    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO users (name, email, password_hash)
                VALUES (?, ?, ?)
                RETURNING id
                """,
                (request.name, request.email, password_hash),
            )
            user_id = cursor.fetchone()["id"]

        return {
            "message": "Your account has been created successfully.",
            "user": {
                "id": user_id,
                "name": request.name,
                "email": request.email,
            },
        }

    except (sqlite3.IntegrityError, psycopg.IntegrityError):
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )




@app.post("/api/auth/login")
def login(request: LoginRequest, http_request: APIRequest):
    now = int(time.time())
    client_host = http_request.client.host if http_request.client else "unknown"
    rate_material = f"{request.email}|{client_host}".encode("utf-8")
    rate_key = hashlib.sha256(rate_material).hexdigest()
    invalid_credentials = False

    with get_connection() as connection:
        rate = connection.execute(
            "SELECT attempts, window_started_at, locked_until "
            "FROM login_rate_limits WHERE key_hash = ?",
            (rate_key,),
        ).fetchone()

        if rate and rate["locked_until"] > now:
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Please try again in 15 minutes.",
            )

        user = connection.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (request.email,),
        ).fetchone()

        if not user or not verify_password(request.password, user["password_hash"]):
            connection.execute(
                """
                INSERT INTO login_rate_limits
                    (key_hash, attempts, window_started_at, locked_until)
                VALUES (?, 1, ?, 0)
                ON CONFLICT(key_hash) DO UPDATE SET
                    attempts = CASE
                        WHEN login_rate_limits.window_started_at <= ? THEN 1
                        ELSE login_rate_limits.attempts + 1
                    END,
                    window_started_at = CASE
                        WHEN login_rate_limits.window_started_at <= ?
                        THEN excluded.window_started_at
                        ELSE login_rate_limits.window_started_at
                    END,
                    locked_until = CASE
                        WHEN login_rate_limits.window_started_at <= ? THEN 0
                        WHEN login_rate_limits.attempts + 1 >= 5 THEN ? + 900
                        ELSE login_rate_limits.locked_until
                    END
                """,
                (rate_key, now, now - 900, now - 900, now - 900, now),
            )
            invalid_credentials = True
        else:
            connection.execute(
                "DELETE FROM login_rate_limits WHERE key_hash = ?", (rate_key,)
            )

            token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            expires_at = now + 7 * 24 * 60 * 60

            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            connection.execute(
                "INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
                (user["id"], token_hash, expires_at),
            )

    # Commit the failed-attempt counter before returning an authentication error.
    if invalid_credentials:
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    return {
        "message": "Login successful.",
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 7 * 24 * 60 * 60,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
        },
    }



def _github_config():
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
    redirect_uri = os.getenv("GITHUB_REDIRECT_URI", "").strip()
    frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if not all((client_id, client_secret, redirect_uri, frontend_url)):
        raise HTTPException(
            status_code=503,
            detail="GitHub sign-in is not configured yet.",
        )
    if redirect_uri.startswith("https://") and not os.getenv("DATABASE_URL", "").strip():
        raise HTTPException(
            status_code=503,
            detail="Configure persistent PostgreSQL before enabling production GitHub sign-in.",
        )
    callback_parts = urlsplit(redirect_uri)
    frontend_parts = urlsplit(frontend_url)
    local_hosts = {"localhost", "127.0.0.1"}
    callback_is_local = callback_parts.scheme == "http" and callback_parts.hostname in local_hosts
    frontend_is_local = frontend_parts.scheme == "http" and frontend_parts.hostname in local_hosts
    if (
        not callback_parts.hostname or callback_parts.username or callback_parts.password
        or not (callback_parts.scheme == "https" or callback_is_local)
    ):
        raise HTTPException(status_code=503, detail="GitHub callback URL must use HTTPS.")
    if callback_parts.path != "/api/auth/github/callback" or callback_parts.query or callback_parts.fragment:
        raise HTTPException(status_code=503, detail="GitHub callback URL path is invalid.")
    if (
        not frontend_parts.hostname or frontend_parts.username or frontend_parts.password
        or not (frontend_parts.scheme == "https" or frontend_is_local)
    ):
        raise HTTPException(status_code=503, detail="Frontend URL must use HTTPS.")
    if frontend_parts.path not in {"", "/"} or frontend_parts.query or frontend_parts.fragment:
        raise HTTPException(status_code=503, detail="FRONTEND_URL must be an origin without a path.")
    return client_id, client_secret, redirect_uri, frontend_url


def _github_json_request(url: str, *, method: str = "GET", data: bytes | None = None, headers: dict | None = None):
    request_headers = {
        "Accept": "application/json",
        "User-Agent": "Saarthi-AI",
    }
    if headers:
        request_headers.update(headers)
    req = URLRequest(url, data=data, headers=request_headers, method=method)
    with urlopen(req, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))


def _github_frontend_redirect(frontend_url: str, *, error: str | None = None, code: str | None = None):
    if code:
        return RedirectResponse(f"{frontend_url}/auth/callback?{urlencode({'code': code})}", status_code=303)
    params = {"oauth_error": error or "failed"}
    return RedirectResponse(f"{frontend_url}/login?{urlencode(params)}", status_code=303)


@app.get("/api/auth/github/start")
def github_oauth_start(request: APIRequest):
    client_id, _, redirect_uri, frontend_url = _github_config()
    intent = request.query_params.get("mode", "login")
    if intent not in {"login", "register"}:
        raise HTTPException(status_code=400, detail="Invalid sign-in mode.")

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    state_hash = hashlib.sha256(state.encode("ascii")).hexdigest()
    expires_at = int(time.time()) + 600

    with get_connection() as connection:
        connection.execute("DELETE FROM oauth_states WHERE expires_at <= ?", (int(time.time()),))
        connection.execute("DELETE FROM oauth_login_codes WHERE expires_at <= ?", (int(time.time()),))
        connection.execute(
            "INSERT INTO oauth_states (state_hash, code_verifier, intent, expires_at) VALUES (?, ?, ?, ?)",
            (state_hash, verifier, intent, expires_at),
        )

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "read:user user:email",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "allow_signup": "true",
    }
    response = RedirectResponse(
        "https://github.com/login/oauth/authorize?" + urlencode(params),
        status_code=302,
    )
    response.set_cookie(
        key="saarthi_oauth_state",
        value=state,
        max_age=600,
        httponly=True,
        secure=redirect_uri.startswith("https://"),
        samesite="lax",
        path="/api/auth/github",
    )
    return response


@app.get("/api/auth/github/callback")
def github_oauth_callback(
    request: APIRequest,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    _, client_secret, redirect_uri, frontend_url = _github_config()
    response = None

    if error:
        response = _github_frontend_redirect(frontend_url, error="cancelled")
    elif (
        not code or not state
        or not code.isascii() or not state.isascii()
        or len(code) > 256 or len(state) > 256
    ):
        response = _github_frontend_redirect(frontend_url, error="invalid_callback")
    else:
        cookie_state = request.cookies.get("saarthi_oauth_state", "")
        if not cookie_state or not hmac.compare_digest(cookie_state, state):
            response = _github_frontend_redirect(frontend_url, error="state_mismatch")
        else:
            state_hash = hashlib.sha256(state.encode("ascii")).hexdigest()
            now = int(time.time())
            with get_connection() as connection:
                state_row = connection.execute(
                    "DELETE FROM oauth_states WHERE state_hash = ? AND expires_at > ? RETURNING code_verifier, intent",
                    (state_hash, now),
                ).fetchone()

            if not state_row:
                response = _github_frontend_redirect(frontend_url, error="state_expired")
            else:
                try:
                    token_payload = _github_json_request(
                        "https://github.com/login/oauth/access_token",
                        method="POST",
                        data=urlencode({
                            "client_id": os.getenv("GITHUB_CLIENT_ID", "").strip(),
                            "client_secret": client_secret,
                            "code": code,
                            "redirect_uri": redirect_uri,
                            "code_verifier": state_row["code_verifier"],
                        }).encode("ascii"),
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                    )
                    github_token = token_payload.get("access_token")
                    if not github_token:
                        raise ValueError("GitHub did not return an access token.")

                    auth_headers = {"Authorization": f"Bearer {github_token}"}
                    profile = _github_json_request(
                        "https://api.github.com/user", headers=auth_headers
                    )
                    emails = _github_json_request(
                        "https://api.github.com/user/emails", headers=auth_headers
                    )
                    verified_email = next(
                        (
                            item.get("email", "").strip().lower()
                            for item in emails
                            if item.get("primary") and item.get("verified") and item.get("email")
                        ),
                        None,
                    )
                    github_id = profile.get("id")
                    github_login = profile.get("login")
                    if not isinstance(github_id, int) or not github_login or not verified_email:
                        raise ValueError("A verified primary GitHub email is required.")

                    display_name = (profile.get("name") or github_login).strip()[:80]
                    avatar_url = profile.get("avatar_url")
                    if avatar_url and not avatar_url.startswith("https://"):
                        avatar_url = None

                    with get_connection() as connection:
                        linked = connection.execute(
                            "SELECT user_id FROM github_accounts WHERE github_id = ?",
                            (github_id,),
                        ).fetchone()
                        if linked:
                            user_id = linked["user_id"]
                            connection.execute(
                                "UPDATE github_accounts SET github_login = ?, avatar_url = ? WHERE user_id = ?",
                                (github_login, avatar_url, user_id),
                            )
                        else:
                            existing = connection.execute(
                                "SELECT id FROM users WHERE email = ?",
                                (verified_email,),
                            ).fetchone()
                            if existing:
                                user_id = existing["id"]
                                prior_link = connection.execute(
                                    "SELECT github_id FROM github_accounts WHERE user_id = ?",
                                    (user_id,),
                                ).fetchone()
                                if prior_link:
                                    raise ValueError("This account is already linked to another GitHub account.")
                            else:
                                if state_row["intent"] == "login":
                                    raise ValueError("No Saarthi account is linked to this GitHub identity yet. Please use Sign up with GitHub.")
                                generated_password = secrets.token_urlsafe(48)
                                cursor = connection.execute(
                                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?) RETURNING id",
                                    (display_name, verified_email, hash_password(generated_password)),
                                )
                                user_id = cursor.fetchone()["id"]

                            connection.execute(
                                "INSERT INTO github_accounts (user_id, github_id, github_login, avatar_url) VALUES (?, ?, ?, ?)",
                                (user_id, github_id, github_login, avatar_url),
                            )

                        login_code = secrets.token_urlsafe(32)
                        login_code_hash = hashlib.sha256(login_code.encode("ascii")).hexdigest()
                        connection.execute(
                            "INSERT INTO oauth_login_codes (code_hash, user_id, expires_at) VALUES (?, ?, ?)",
                            (login_code_hash, user_id, now + 120),
                        )

                    response = _github_frontend_redirect(frontend_url, code=login_code)
                except Exception:
                    response = _github_frontend_redirect(frontend_url, error="github_auth_failed")

    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(
        key="saarthi_oauth_state",
        path="/api/auth/github",
        secure=redirect_uri.startswith("https://"),
        httponly=True,
        samesite="lax",
    )
    return response


@app.post("/api/auth/github/exchange")
def github_oauth_exchange(request: GithubCodeExchangeRequest):
    code_hash = hashlib.sha256(request.code.encode("ascii")).hexdigest()
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    expires_at = now + 7 * 24 * 60 * 60

    with get_connection() as connection:
        consumed = connection.execute(
            "DELETE FROM oauth_login_codes WHERE code_hash = ? AND expires_at > ? RETURNING user_id",
            (code_hash, now),
        ).fetchone()
        if not consumed:
            raise HTTPException(status_code=400, detail="This sign-in link is invalid or has expired.")

        user = connection.execute(
            "SELECT id, name, email FROM users WHERE id = ?",
            (consumed["user_id"],),
        ).fetchone()
        if not user:
            raise HTTPException(status_code=400, detail="This sign-in could not be completed.")

        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        connection.execute(
            "INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
            (user["id"], token_hash, expires_at),
        )

    return {
        "message": "GitHub sign-in successful.",
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 7 * 24 * 60 * 60,
        "user": {"id": user["id"], "name": user["name"], "email": user["email"]},
    }


def _consume_ai_request(user_id: int):
    now = int(time.time())
    with get_connection() as connection:
        usage = connection.execute(
            """
            INSERT INTO tutor_rate_limits (user_id, requests, window_started_at)
            VALUES (?, 1, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                requests = CASE
                    WHEN tutor_rate_limits.window_started_at <= ? THEN 1
                    ELSE tutor_rate_limits.requests + 1
                END,
                window_started_at = CASE
                    WHEN tutor_rate_limits.window_started_at <= ?
                    THEN excluded.window_started_at
                    ELSE tutor_rate_limits.window_started_at
                END
            RETURNING requests
            """,
            (user_id, now, now - 3600, now - 3600),
        ).fetchone()

    if usage["requests"] > 20:
        raise HTTPException(
            status_code=429,
            detail="You've reached the hourly Saarthi AI usage limit. Please try again later.",
        )


def _authenticated_user(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")

    token = authorization[7:].strip()
    if not token or len(token) > 512:
        raise HTTPException(status_code=401, detail="Invalid session.")

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with get_connection() as connection:
        user = connection.execute(
            """
            SELECT users.id, users.name, users.email
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ? AND sessions.expires_at > ?
            """,
            (token_hash, int(time.time())),
        ).fetchone()

    if not user:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    return dict(user)


@app.get("/api/auth/me")
def current_user(authorization: str | None = Header(default=None)):
    return {"user": _authenticated_user(authorization)}


@app.post("/api/auth/logout")
def logout(authorization: str | None = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with get_connection() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (token_hash,)
            )
    return {"message": "Logged out successfully."}




def send_password_reset_email(recipient: str, otp: str):
    subject = "Your Saarthi AI password reset code"
    body = f"""Hello,

Your Saarthi AI password reset code is: {otp}

This code expires in 10 minutes.
You can request another code after 60 seconds.

If you did not request this, you can ignore this email.

Saarthi AI Support
"""

    brevo_api_key = os.getenv("BREVO_API_KEY", "").strip()
    if brevo_api_key:
        sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()
        if not sender_email:
            raise RuntimeError("BREVO_SENDER_EMAIL is required when Brevo is configured.")

        payload = {
            "sender": {
                "name": os.getenv("BREVO_SENDER_NAME", "Saarthi AI").strip() or "Saarthi AI",
                "email": sender_email,
            },
            "to": [{"email": recipient}],
            "subject": subject,
            "textContent": body,
        }
        request = URLRequest(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "accept": "application/json",
                "api-key": brevo_api_key,
                "content-type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=15) as response:
            if response.status not in (200, 201, 202):
                raise RuntimeError("Brevo did not accept the email request.")
        return

    # Gmail SMTP remains available for local development. Render Free blocks
    # outbound SMTP ports, so configure BREVO_API_KEY for the hosted service.
    smtp_email = os.getenv("SMTP_EMAIL", "").strip()
    smtp_password = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "")
    if not smtp_email or not smtp_password:
        raise RuntimeError("Configure Brevo API or Gmail SMTP for email delivery.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"Saarthi AI <{smtp_email}>"
    message["To"] = recipient
    message.set_content(body)

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(smtp_email, smtp_password)
        server.send_message(message)

@app.post("/api/auth/password-reset/request")
def request_password_reset(request: PasswordResetRequest):
    now = int(time.time())

    with get_connection() as connection:
        user = connection.execute(
            "SELECT id FROM users WHERE email = ?",
            (request.email,),
        ).fetchone()

        if not user:
            return {"message": "If this email is registered, a reset code will be sent."}

        existing = connection.execute(
            "SELECT last_sent_at FROM password_reset_otps WHERE email = ?",
            (request.email,),
        ).fetchone()

        if existing and now - existing["last_sent_at"] < 60:
            raise HTTPException(
                status_code=429,
                detail="Please wait 60 seconds before requesting another code.",
            )

    otp = f"{secrets.randbelow(1000000):06d}"
    salt = secrets.token_bytes(16)
    otp_hash = hash_otp(otp, salt)

    # Persist the OTP before attempting delivery. If the provider accepts the
    # email but the request times out, the delivered code must still be valid.
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO password_reset_otps
                (email, otp_salt, otp_hash, expires_at, attempts,
                 last_sent_at, reset_token_hash, reset_token_expires_at)
            VALUES (?, ?, ?, ?, 0, ?, NULL, NULL)
            ON CONFLICT(email) DO UPDATE SET
                otp_salt = excluded.otp_salt,
                otp_hash = excluded.otp_hash,
                expires_at = excluded.expires_at,
                attempts = 0,
                last_sent_at = excluded.last_sent_at,
                reset_token_hash = NULL,
                reset_token_expires_at = NULL
            """,
            (request.email, salt.hex(), otp_hash, now + 600, now),
        )

    try:
        send_password_reset_email(request.email, otp)
    except Exception:
        # Keep the short-lived record: delivery may have succeeded remotely
        # even if the provider connection timed out before confirming it.
        raise HTTPException(
            status_code=503,
            detail="Email delivery failed. Please try again after 60 seconds.",
        )

    return {"message": "If this email is registered, a reset code will be sent."}


@app.post("/api/auth/password-reset/verify")
def verify_password_reset_otp(request: VerifyOtpRequest):
    now = int(time.time())

    with get_connection() as connection:
        record = connection.execute(
            "SELECT * FROM password_reset_otps WHERE email = ?",
            (request.email,),
        ).fetchone()

        if not record or record["expires_at"] <= now:
            raise HTTPException(status_code=400, detail="Invalid or expired OTP. Request a new code.")

        if record["attempts"] >= 5:
            raise HTTPException(status_code=429, detail="Too many incorrect attempts. Request a new code.")

        salt = bytes.fromhex(record["otp_salt"])
        supplied_hash = hash_otp(request.otp, salt)

        if not hmac.compare_digest(supplied_hash, record["otp_hash"]):
            connection.execute(
                "UPDATE password_reset_otps SET attempts = attempts + 1 WHERE email = ?",
                (request.email,),
            )
            incorrect_otp = True
        else:
            incorrect_otp = False
            reset_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(reset_token.encode("utf-8")).hexdigest()

            connection.execute(
                """
                UPDATE password_reset_otps
                SET reset_token_hash = ?, reset_token_expires_at = ?
                WHERE email = ?
                """,
                (token_hash, now + 600, request.email),
            )

    # Let the transaction context commit the failed-attempt counter before
    # returning the HTTP error. Raising inside the context would roll it back.
    if incorrect_otp:
        raise HTTPException(status_code=400, detail="Incorrect OTP.")

    return {"message": "Email verified.", "reset_token": reset_token}


@app.post("/api/auth/password-reset/complete")
def complete_password_reset(request: CompletePasswordResetRequest):
    now = int(time.time())
    token_hash = hashlib.sha256(request.reset_token.encode("utf-8")).hexdigest()
    new_hash = hash_password(request.new_password)

    with get_connection() as connection:
        record = connection.execute(
            """
            SELECT reset_token_hash, reset_token_expires_at
            FROM password_reset_otps WHERE email = ?
            """,
            (request.email,),
        ).fetchone()

        if (
            not record
            or not record["reset_token_hash"]
            or not record["reset_token_expires_at"]
            or record["reset_token_expires_at"] <= now
            or not hmac.compare_digest(token_hash, record["reset_token_hash"])
        ):
            raise HTTPException(status_code=400, detail="Reset session expired. Verify your OTP again.")

        cursor = connection.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (new_hash, request.email),
        )

        if cursor.rowcount != 1:
            raise HTTPException(status_code=404, detail="Account not found.")

        connection.execute(
            "DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = ?)",
            (request.email,),
        )
        connection.execute(
            "DELETE FROM password_reset_otps WHERE email = ?",
            (request.email,),
        )

    return {"message": "Password reset successfully. Please log in with your new password."}


@app.get("/api/learning/summary")
def learning_summary(
    authorization: str | None = Header(default=None),
    local_date: str | None = None,
):
    user = _authenticated_user(authorization)
    today = calendar_date.today().isoformat()
    if local_date:
        try:
            today = calendar_date.fromisoformat(local_date).isoformat()
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid local date.")
    with get_connection() as connection:
        totals = connection.execute(
            """
            SELECT COALESCE(SUM(minutes), 0) AS total_minutes,
                   COUNT(*) AS sessions_count
            FROM learning_sessions WHERE user_id = ?
            """,
            (user["id"],),
        ).fetchone()
        daily = connection.execute(
            """
            SELECT COALESCE(SUM(minutes), 0) AS today_minutes
            FROM learning_sessions
            WHERE user_id = ? AND DATE(created_at) = DATE(?)
            """,
            (user["id"], today),
        ).fetchone()
        recent = connection.execute(
            """
            SELECT id, minutes, topic, created_at
            FROM learning_sessions WHERE user_id = ?
            ORDER BY id DESC LIMIT 5
            """,
            (user["id"],),
        ).fetchall()

    return {
        "user": user,
        "total_minutes": int(totals["total_minutes"] or 0),
        "sessions_count": int(totals["sessions_count"] or 0),
        "today_minutes": int(daily["today_minutes"] or 0),
        "recent_sessions": [dict(item) for item in recent],
    }


@app.post("/api/learning/sessions", status_code=201)
def log_learning_session(
    request: LearningSessionRequest,
    authorization: str | None = Header(default=None),
):
    user = _authenticated_user(authorization)
    topic = request.topic.strip()[:80] or "General learning"
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO learning_sessions (user_id, minutes, topic)
            VALUES (?, ?, ?) RETURNING id, minutes, topic, created_at
            """,
            (user["id"], request.minutes, topic),
        )
        session = cursor.fetchone()
    return {"session": dict(session)}


def _validate_quiz_questions(questions, expected_count=10):
    if not isinstance(questions, list) or len(questions) != expected_count:
        raise ValueError(f"A quiz must contain exactly {expected_count} questions.")
    cleaned = []
    for item in questions:
        if not isinstance(item, dict):
            raise ValueError("Invalid quiz question.")
        question = str(item.get("question", "")).strip()
        options = item.get("options")
        correct = item.get("correct_index")
        explanation = str(item.get("explanation", "")).strip()
        if (
            not question or len(question) > 500
            or not isinstance(options, list) or len(options) != 4
            or any(not isinstance(option, str) or not option.strip() or len(option) > 200 for option in options)
            or not isinstance(correct, int) or isinstance(correct, bool) or correct not in range(4)
            or not explanation or len(explanation) > 700
        ):
            raise ValueError("The generated quiz did not match the required format.")
        cleaned.append({
            "question": question,
            "options": [option.strip() for option in options],
            "correct_index": correct,
            "explanation": explanation,
        })
    return cleaned


@app.post("/api/quizzes/generate", status_code=201)
def generate_quiz(
    request: QuizGenerateRequest,
    authorization: str | None = Header(default=None),
):
    user = _authenticated_user(authorization)
    _consume_ai_request(user["id"])
    if os.getenv("MOCK_QUIZ", "true").lower() == "true":
        questions = [
            {
                "question": f"Which statement best describes {request.topic}?",
                "options": [
                    f"A core idea related to {request.topic}",
                    "An unrelated concept",
                    "A random historical event",
                    "None of these concepts",
                ],
                "correct_index": 0,
                "explanation": f"The first option is the best general description of {request.topic}. This is a development preview, not a live AI-generated question.",
            },
            {
                "question": f"Why is it useful to study {request.topic}?",
                "options": [
                    "Only to memorise words",
                    "To understand its ideas and practical applications",
                    "To avoid asking questions",
                    "It has no applications",
                ],
                "correct_index": 1,
                "explanation": f"Understanding concepts and applications makes learning {request.topic} more useful.",
            },
            {
                "question": f"What is a good way to learn {request.topic}?",
                "options": [
                    "Skip the fundamentals",
                    "Memorise without context",
                    "Build concepts step by step and practise",
                    "Avoid examples",
                ],
                "correct_index": 2,
                "explanation": "Progressive learning and practice help build durable understanding.",
            },
            {
                "question": f"When checking your understanding of {request.topic}, what should you do?",
                "options": [
                    "Ignore mistakes",
                    "Review explanations and correct misconceptions",
                    "Guess every answer",
                    "Stop practising",
                ],
                "correct_index": 1,
                "explanation": "Reviewing mistakes and explanations helps identify knowledge gaps.",
            },
            {
                "question": f"What should you do after completing a {request.topic} quiz?",
                "options": [
                    "Review each answer and revisit weak areas",
                    "Delete all notes",
                    "Never practise again",
                    "Only look at the score",
                ],
                "correct_index": 0,
                "explanation": "A quiz is most useful when you review the reasoning and practise weak areas.",
            },
        ]
        questions = (questions * ((request.question_count + len(questions) - 1) // len(questions)))[:request.question_count]
    else:
        api_key = os.getenv("SARVAM_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(status_code=503, detail="AI quiz generation is not configured.")
        try:
            client = SarvamAI(api_subscription_key=api_key)
            response = client.chat.completions_v2(
                model=os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b-conversations"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            f"Create exactly {request.question_count} educational multiple-choice questions. "
                            "Return only valid JSON, no markdown, with this exact shape: "
                            '{"questions":[{"question":"...","options":["A","B","C","D"],'
                            '"correct_index":0,"explanation":"..."}]}. '
                            "Each question must have four distinct options, exactly one correct answer, "
                            "a correct_index from 0 to 3, and a concise factual explanation. "
                            "Avoid ambiguous questions and unsupported facts. Match the selected learner level, "
                            "subject, exam pattern and difficulty. Do not invent official syllabus claims."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Audience: {request.audience}. Grade/Class: {request.grade_level or 'Not specified'}. "
                            f"Exam: {request.exam or 'General practice'}. Subject: {request.subject}. "
                            f"Topic: {request.topic}. Difficulty: {request.difficulty}. "
                            f"Question count: {request.question_count}. Language: {request.language}. "
                            "Create level-appropriate questions that resemble the selected exam's style."

                        ),
                    },
                ],
                max_tokens=min(8000, 1800 + request.question_count * 120),
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.split("```", 1)[1]
                if raw.lstrip().startswith("json"):
                    raw = raw.lstrip()[4:]
                raw = raw.rsplit("```", 1)[0].strip()
            payload = json.loads(raw)
            questions = _validate_quiz_questions(payload.get("questions"), request.question_count)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=502, detail="Could not create a valid quiz. Please try again.")

    try:
        questions = _validate_quiz_questions(questions, request.question_count)
    except ValueError:
        raise HTTPException(status_code=502, detail="Quiz generation returned an invalid question set.")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO quizzes (user_id, topic, language, questions_json)
            VALUES (?, ?, ?, ?) RETURNING id, topic, language, created_at
            """,
            (user["id"], request.topic.strip(), request.language, json.dumps(questions, ensure_ascii=False)),
        )
        quiz = dict(cursor.fetchone())
        exam_key = request.exam.strip().lower()
        if exam_key in {"cuet", "cuet ug", "cuet-ug"}:
            marks_correct, marks_incorrect = 5, -1
        elif exam_key in {"jee mains", "jee main", "neet"}:
            marks_correct, marks_incorrect = 4, -1
        else:
            marks_correct, marks_incorrect = 1, 0
        connection.execute(
            """
            INSERT INTO quiz_details
            (quiz_id, audience, grade_level, exam, subject, difficulty,
             question_count, duration_seconds, marks_correct, marks_incorrect)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (quiz["id"], request.audience, request.grade_level, request.exam,
             request.subject, request.difficulty, request.question_count,
             request.duration_minutes * 60, marks_correct, marks_incorrect),
        )

    return {
        "quiz": quiz,
        "questions": [
            {"question": item["question"], "options": item["options"]}
            for item in questions
        ],
        "mode": "mock" if os.getenv("MOCK_QUIZ", "true").lower() == "true" else "sarvam",
        "settings": {
            "duration_seconds": request.duration_minutes * 60,
            "marks_correct": marks_correct,
            "marks_incorrect": marks_incorrect,
        },
    }


@app.post("/api/quizzes/{quiz_id}/submit")
def submit_quiz(
    quiz_id: int,
    request: QuizSubmitRequest,
    authorization: str | None = Header(default=None),
):
    user = _authenticated_user(authorization)
    with get_connection() as connection:
        quiz = connection.execute(
            """
            SELECT q.id, q.questions_json, d.duration_seconds, d.marks_correct, d.marks_incorrect
            FROM quizzes q JOIN quiz_details d ON d.quiz_id = q.id
            WHERE q.id = ? AND q.user_id = ?
            """,
            (quiz_id, user["id"]),
        ).fetchone()
        if not quiz:
            raise HTTPException(status_code=404, detail="Quiz not found.")
        previous = connection.execute(
            "SELECT id FROM quiz_attempts WHERE quiz_id = ? AND user_id = ?",
            (quiz_id, user["id"]),
        ).fetchone()
        if previous:
            raise HTTPException(status_code=409, detail="This quiz has already been submitted.")
        questions = json.loads(quiz["questions_json"])
        if len(request.answers) != len(questions):
            raise HTTPException(status_code=422, detail="Answer count does not match this quiz.")
        if request.elapsed_seconds > int(quiz["duration_seconds"]) + 15:
            raise HTTPException(status_code=422, detail="The quiz time limit has expired.")
        correct_count = sum(
            1 for index, answer in enumerate(request.answers)
            if answer is not None and answer == questions[index]["correct_index"]
        )
        wrong_count = sum(
            1 for index, answer in enumerate(request.answers)
            if answer is not None and answer != questions[index]["correct_index"]
        )
        unanswered_count = len(questions) - correct_count - wrong_count
        attempted_count = correct_count + wrong_count
        score = correct_count * int(quiz["marks_correct"]) + wrong_count * int(quiz["marks_incorrect"])
        cursor = connection.execute(
            """
            INSERT INTO quiz_attempts (quiz_id, user_id, answers_json, score, total)
            VALUES (?, ?, ?, ?, ?) RETURNING id, score, total, created_at
            """,
            (quiz_id, user["id"], json.dumps(request.answers), score, len(questions)),
        )
        attempt = dict(cursor.fetchone())
        connection.execute(
            """
            INSERT INTO quiz_attempt_details
            (attempt_id, elapsed_seconds, attempted_count, correct_count, wrong_count,
             unanswered_count, awarded_score)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (attempt["id"], request.elapsed_seconds, attempted_count, correct_count,
             wrong_count, unanswered_count, score),
        )

    return {
        "attempt": attempt,
        "results": [
            {
                "question": item["question"],
                "options": item["options"],
                "selected_index": request.answers[index],
                "correct_index": item["correct_index"],
                "correct": request.answers[index] == item["correct_index"],
                "explanation": item["explanation"],
            }
            for index, item in enumerate(questions)
        ],
        "summary": {
            "correct": correct_count,
            "wrong": wrong_count,
            "unanswered": unanswered_count,
            "attempted": attempted_count,
            "score": score,
            "max_score": len(questions) * int(quiz["marks_correct"]),
            "elapsed_seconds": request.elapsed_seconds,
            "duration_seconds": int(quiz["duration_seconds"]),
            "marks_correct": int(quiz["marks_correct"]),
            "marks_incorrect": int(quiz["marks_incorrect"]),
        },
    }


@app.get("/api/quizzes/recent")
def recent_quizzes(authorization: str | None = Header(default=None)):
    user = _authenticated_user(authorization)
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT q.id, q.topic, q.language, q.created_at,
                   a.score, a.total, a.created_at AS attempted_at,
                   d.audience, d.grade_level, d.exam, d.subject, d.difficulty,
                   d.question_count, d.duration_seconds,
                   d.question_count * d.marks_correct AS max_score,
                   ad.elapsed_seconds, ad.correct_count, ad.wrong_count, ad.unanswered_count
            FROM quizzes q
            JOIN quiz_details d ON d.quiz_id = q.id
            LEFT JOIN quiz_attempts a ON a.quiz_id = q.id AND a.user_id = q.user_id
            LEFT JOIN quiz_attempt_details ad ON ad.attempt_id = a.id
            WHERE q.user_id = ?
            ORDER BY q.id DESC LIMIT 20
            """,
            (user["id"],),
        ).fetchall()
    return {"items": [dict(item) for item in rows]}


LANGUAGE_CODES = {
    "English": "en-IN",
    "Hindi": "hi-IN",
    "Bengali": "bn-IN",
    "Tamil": "ta-IN",
    "Telugu": "te-IN",
    "Marathi": "mr-IN",
}

TTS_SPEAKERS = {
    "English": "ratan",
    "Hindi": "shubh",
    "Bengali": "rehan",
    "Tamil": "ratan",
    "Telugu": "shubh",
    "Marathi": "ratan",
}


@app.post("/api/tutor/voice/transcribe")
async def transcribe_tutor_voice(
    request: APIRequest,
    authorization: str | None = Header(default=None),
    language: str = "auto",
):
    user = _authenticated_user(authorization)
    if os.getenv("MOCK_VOICE", "true").lower() == "true":
        raise HTTPException(
            status_code=503,
            detail="Voice services are disabled in safe development mode. Set MOCK_VOICE=false to enable Saaras and Bulbul API calls.",
        )

    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Sarvam voice services are not configured.")

    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    allowed_types = {
        "audio/webm", "audio/wav", "audio/x-wav", "audio/mpeg",
        "audio/mp4", "audio/ogg", "audio/aac", "audio/flac",
    }
    if content_type not in allowed_types:
        raise HTTPException(status_code=415, detail="Unsupported audio format.")

    audio_buffer = bytearray()
    async for chunk in request.stream():
        if len(audio_buffer) + len(chunk) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Audio file exceeds the 10 MB limit.")
        audio_buffer.extend(chunk)
    audio_bytes = bytes(audio_buffer)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="No audio was received.")

    language = language.strip()
    if language != "auto" and language not in LANGUAGE_CODES:
        raise HTTPException(status_code=422, detail="Unsupported transcription language.")

    _consume_ai_request(user["id"])
    audio_file = io.BytesIO(audio_bytes)
    audio_extensions = {
        "audio/webm": "webm",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "audio/mpeg": "mp3",
        "audio/mp4": "mp4",
        "audio/ogg": "ogg",
        "audio/aac": "aac",
        "audio/flac": "flac",
    }
    audio_file.name = f"saarthi-voice-input.{audio_extensions[content_type]}"
    kwargs = {
        "file": audio_file,
        "model": "saaras:v4",
        "mode": "codemix" if language == "Hindi" else "transcribe",
    }
    if language != "auto":
        kwargs["language_code"] = LANGUAGE_CODES[language]

    try:
        client = SarvamAI(api_subscription_key=api_key)
        response = client.speech_to_text.transcribe(**kwargs)
        transcript = getattr(response, "transcript", "") or ""
        if not transcript.strip():
            raise RuntimeError("Saaras returned an empty transcript.")
        return {
            "transcript": transcript.strip(),
            "language_code": getattr(response, "language_code", None),
            "model": "saaras:v4",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=502, detail="Voice transcription failed. Please try again.")


@app.post("/api/tutor/translate")
def translate_tutor_answer(
    request: TutorTranslationRequest,
    authorization: str | None = Header(default=None),
):
    user = _authenticated_user(authorization)
    if os.getenv("MOCK_TRANSLATION", "true").lower() == "true":
        raise HTTPException(
            status_code=503,
            detail="Translation is disabled in safe development mode. Set MOCK_TRANSLATION=false to enable Mayura API calls.",
        )

    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Sarvam translation is not configured.")

    target_language_code = LANGUAGE_CODES.get(request.target_language.strip())
    if not target_language_code:
        raise HTTPException(status_code=422, detail="Unsupported translation language.")

    chunks = textwrap.wrap(
        request.text.strip(),
        width=1000,
        break_long_words=True,
        break_on_hyphens=False,
    )

    translated_chunks = []
    detected_source = None
    try:
        client = SarvamAI(api_subscription_key=api_key)
        for chunk in chunks:
            _consume_ai_request(user["id"])
            options = {
                "input": chunk,
                "source_language_code": "auto",
                "target_language_code": target_language_code,
                "model": "mayura:v1",
                "mode": "modern-colloquial",
            }
            if target_language_code != "en-IN":
                options["output_script"] = "fully-native"
            response = client.text.translate(**options)
            translated = getattr(response, "translated_text", "") or ""
            if not translated.strip():
                raise RuntimeError("Mayura returned an empty translation.")
            translated_chunks.append(translated.strip())
            detected_source = getattr(response, "source_language_code", detected_source)

        return {
            "translated_text": " ".join(translated_chunks),
            "source_language_code": detected_source,
            "target_language_code": target_language_code,
            "model": "mayura:v1",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=502, detail="Translation failed. Please try again.")


@app.post("/api/tutor/voice/speak")
def speak_tutor_answer(
    request: TutorVoiceRequest,
    authorization: str | None = Header(default=None),
):
    user = _authenticated_user(authorization)
    if os.getenv("MOCK_VOICE", "true").lower() == "true":
        raise HTTPException(
            status_code=503,
            detail="Voice services are disabled in safe development mode. Set MOCK_VOICE=false to enable Saaras and Bulbul API calls.",
        )

    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Sarvam voice services are not configured.")

    language_code = LANGUAGE_CODES.get(request.language.strip())
    if not language_code:
        raise HTTPException(status_code=422, detail="Unsupported speech language.")

    _consume_ai_request(user["id"])
    try:
        client = SarvamAI(api_subscription_key=api_key)
        response = client.text_to_speech.convert(
            text=request.text.strip(),
            language_code=language_code,
            model=os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
            speaker=os.getenv("SARVAM_TTS_SPEAKER", "").strip() or TTS_SPEAKERS[request.language.strip()],
            output_audio_codec="mp3",
        )
        audios = getattr(response, "audios", None) or []
        if not audios or not isinstance(audios[0], str):
            raise RuntimeError("Bulbul returned no audio.")
        return {
            "audio_base64": audios[0],
            "mime_type": "audio/mpeg",
            "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=502, detail="Speech generation failed. Please try again.")


@app.get("/api/tutor/history")
def tutor_history(authorization: str | None = Header(default=None)):
    user = _authenticated_user(authorization)
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, question, answer, language, mode, created_at
            FROM tutor_history WHERE user_id = ?
            ORDER BY id DESC LIMIT 20
            """,
            (user["id"],),
        ).fetchall()
    return {"items": [dict(item) for item in rows]}


@app.post("/api/tutor/chat", response_model=TutorResponse)
def tutor_chat(
    request: TutorRequest,
    authorization: str | None = Header(default=None),
):
    user = _authenticated_user(authorization)
    _consume_ai_request(user["id"])
    with get_connection() as connection:
        previous_turns = connection.execute(
            """
            SELECT question, answer
            FROM tutor_history
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 8
            """,
            (user["id"],),
        ).fetchall()

    conversation_messages = []
    for turn in reversed(previous_turns):
        conversation_messages.extend([
            {"role": "user", "content": turn["question"]},
            {"role": "assistant", "content": turn["answer"]},
        ])

    if os.getenv("MOCK_AI", "true").lower() == "true":
        answer = (
            f"This is a development response for: {request.message}. "
            "The live Sarvam AI tutor will explain this topic here."
        )
        mode = "mock"
    else:
        api_key = os.getenv("SARVAM_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(
                status_code=503,
                detail="The AI tutor is not configured yet. Please try again later.",
            )

        try:
            client = SarvamAI(api_subscription_key=api_key)
            response = client.chat.completions_v2(
                model=os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b-conversations"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are Saarthi AI, a friendly multilingual learning tutor. "
                            f"Explain concepts clearly in {request.language}. "
                            "Use simple language, accurate explanations and examples. "
                            "Break complex ideas into small steps. "
                            "If useful, include one short example and a quick recap. "
                            "Use the conversation context to answer follow-up questions. "
                            "If a question is ambiguous, ask one short clarifying question."
                        ),
                    },
                    *conversation_messages,
                    {"role": "user", "content": request.message},
                ],
                max_tokens=500,
            )
            answer = response.choices[0].message.content
            if not answer or not answer.strip():
                raise RuntimeError("Sarvam returned an empty response.")
            answer = answer.strip()
            mode = "sarvam"
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=502,
                detail="The AI tutor could not generate a response. Please try again.",
            )

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO tutor_history (user_id, question, answer, language, mode)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user["id"], request.message.strip(), answer, request.language, mode),
        )
    return TutorResponse(answer=answer, mode=mode)

