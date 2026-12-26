# Saarthi AI

Saarthi AI is a multilingual AI learning assistant built for the Sarvam AI Year End Hackathon.

## Current product features
- GitHub OAuth account registration and sign-in
- Account-backed learning dashboard and daily learning goals
- Learning-session history and personal activity summary
- Authenticated AI tutor with private, per-account conversation history
- Sarvam 105B chat integration (development mock mode is enabled by default)
- Saaras v4 speech-to-text for short voice questions
- Bulbul text-to-speech with spoken tutor answers
- Mayura conversational translation for tutor explanations
- Interactive five-question quizzes with server-side scoring, explanations and account history
- Microphone recording, audio playback and answer translation in the Angular tutor
- Multilingual tutor responses for supported language prompts

## Next planned features
- Structured revision plans and topic-wise learning paths

## Sarvam product integration status

| Sarvam product | Saarthi AI use | Status |
| --- | --- | --- |
| Sarvam 105B | Multilingual AI tutor and contextual follow-up answers | Integrated; real API calls remain opt-in |
| Saaras v4 | Speech-to-text for short spoken questions | Implemented; real API calls opt-in |
| Bulbul v3 | Text-to-speech for spoken tutor answers | Implemented; real API calls opt-in |
| Mayura v1 | Conversational translation of tutor explanations | Implemented; real API calls opt-in |

Do not mark a product as used in the hackathon submission until its corresponding integration is implemented and tested. The development mock mode is not counted as a live Sarvam API integration.

## Technology
- Python
- Sarvam AI SDK
- Angular (frontend)

## Setup
1. Clone this repository.
2. Create a Python virtual environment.
3. Install dependencies.
4. Copy `.env.example` to `.env` and add your configuration.
5. Keep `MOCK_AI=true`, `MOCK_VOICE=true`, `MOCK_TRANSLATION=true` and `MOCK_QUIZ=true` while developing without using API credits. Set `MOCK_AI=false` only when you intentionally want to call Sarvam 105B; set `MOCK_VOICE=false` separately to enable Saaras and Bulbul, `MOCK_TRANSLATION=false` to enable Mayura, and `MOCK_QUIZ=false` to enable live quiz generation.

Never commit API keys or `.env` files.


## Local database and PostgreSQL migration

Local development uses SQLite by default. Hosted deployments can use PostgreSQL by setting `DATABASE_URL`.

To preview a one-time migration from the local SQLite database to an **empty** PostgreSQL database:

```powershell
$env:DATABASE_URL = "your-Neon-connection-string"
python backend/scripts/migrate_sqlite_to_postgres.py
```

The default is a dry run. It reports row counts and does not copy account data. The migration utility creates the empty target schema if needed and refuses to copy data when any target table already contains rows.

After checking the source path and target counts, run the actual copy explicitly:

```powershell
python backend/scripts/migrate_sqlite_to_postgres.py --apply
```

The script preserves user IDs, password hashes, sessions, password-reset records, login-throttle state, linked GitHub identities, learning sessions, tutor conversation history, and tutor usage limits. Keep the SQLite source and a separate backup until the migrated database has been verified. Never paste database URLs or credentials into chat or commit them to Git.


## GitHub account registration and sign-in

The login and signup pages use the same GitHub OAuth application with separate intents. Configure the backend as a confidential server-side OAuth client; **never put the GitHub client secret in Angular, source control, or browser storage**.

1. Create an OAuth App in GitHub Developer Settings.
2. Set its Homepage URL to the exact frontend origin used by Saarthi AI.
3. Set its Authorization callback URL to the exact value of `GITHUB_REDIRECT_URI`.
4. Request only `read:user` and `user:email`; Saarthi AI does not need repository access.
5. Set these variables locally in the root `.env`, or in Render's environment settings:
   - `GITHUB_CLIENT_ID`
   - `GITHUB_CLIENT_SECRET`
   - `GITHUB_REDIRECT_URI`
   - `FRONTEND_URL`
6. Add the production frontend origin to `CORS_ORIGINS` and keep the callback on HTTPS. Production OAuth deliberately refuses to start until `DATABASE_URL` points to persistent PostgreSQL; this prevents accounts from being written to Render Free's ephemeral filesystem.

Local development defaults:
- Homepage: `http://localhost:4200`
- Callback: `http://127.0.0.1:8000/api/auth/github/callback`
- Frontend origin: `http://localhost:4200`

Current production deployment values:
- Vercel frontend origin / OAuth App Homepage URL: `https://seekho-ai-anuj-upadhayays-projects.vercel.app`
- Render callback / OAuth App Authorization callback URL: `https://saarthi-ai-api-o1b0.onrender.com/api/auth/github/callback`
- Set `FRONTEND_URL` to the Vercel frontend origin above.
- Include that exact Vercel origin in `CORS_ORIGINS`.

The implementation uses a random one-time state bound to an HttpOnly, SameSite=Lax cookie, PKCE S256, a server-side client secret, a verified primary GitHub email, and a short-lived one-time exchange code. GitHub's access token is used only by the backend to fetch the user's profile and verified email; it is not returned to the browser or stored. The Saarthi session is issued only after the one-time code is atomically consumed.

GitHub OAuth credentials are required before the buttons can complete sign-in. Never send the client secret in chat. The migration utility also preserves linked GitHub identities when moving SQLite data to PostgreSQL.


## Learning API

All learning and tutor endpoints require the Saarthi session token in the `Authorization: Bearer <token>` header.

- `GET /api/learning/summary` — account profile, total learning time, session count, today's minutes and recent sessions.
- `POST /api/learning/sessions` — save a completed learning session (1–180 minutes, optional topic).
- `GET /api/tutor/history` — retrieve the latest 20 conversation turns for the signed-in account.
- `POST /api/tutor/chat` — generate a tutor answer and save it to that account's private history.
- `POST /api/tutor/voice/transcribe` — transcribe a short raw audio upload with Saaras v4 (authenticated; WebM/WAV/MP3 and other supported formats; 10 MB upload cap).
- `POST /api/tutor/voice/speak` — generate MP3 speech from tutor text with Bulbul (authenticated; maximum 2,500 characters).
- `POST /api/tutor/translate` — translate tutor explanations with Mayura v1 into the selected Indian language (authenticated; up to 2,500 characters, internally chunked to the 1,000-character Mayura limit).
- `POST /api/quizzes/generate` — generate five MCQs by topic, language and difficulty (authenticated; real 105B generation is opt-in).
- `POST /api/quizzes/{quiz_id}/submit` — score a quiz on the server, save the attempt and return explanations (one submission per quiz).
- `GET /api/quizzes/recent` — list the signed-in learner's recent quizzes and scores.

The tutor uses up to the previous eight conversation turns as context. User histories are isolated by account. Tutor and voice APIs reject unauthenticated requests and share a per-account limit of 20 Sarvam operations per hour to protect API credits.
