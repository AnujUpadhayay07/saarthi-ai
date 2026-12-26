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
from contextlib import contextmanager
from email.message import EmailMessage
from urllib.request import Request as URLRequest, urlopen
from urllib.parse import urlencode
from pathlib import Path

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


@app.get("/api/auth/me")
def current_user(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")

    token = authorization[7:].strip()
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

    return {"user": dict(user)}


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


@app.post("/api/tutor/chat", response_model=TutorResponse)
def tutor_chat(request: TutorRequest):
    if os.getenv("MOCK_AI", "true").lower() == "true":
        return TutorResponse(
            answer=(
                f"This is a development response for: {request.message}. "
                "The live Sarvam AI tutor will explain this topic here."
            ),
            mode="mock",
        )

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
                        "If a question is ambiguous, ask one short clarifying question."
                    ),
                },
                {"role": "user", "content": request.message},
            ],
            max_tokens=500,
        )
        answer = response.choices[0].message.content
        if not answer or not answer.strip():
            raise RuntimeError("Sarvam returned an empty response.")
        return TutorResponse(answer=answer.strip(), mode="sarvam")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="The AI tutor could not generate a response. Please try again.",
        )

