# Saarthi AI

Saarthi AI is a multilingual AI learning assistant built for the Sarvam AI Year End Hackathon.

## Project direction
- AI-powered tutoring with Sarvam AI
- Multilingual learning experience
- Voice-first learning (planned)
- Interactive quizzes and learning progress (planned)

## Technology
- Python
- Sarvam AI SDK
- Angular (frontend)

## Setup
1. Clone this repository.
2. Create a Python virtual environment.
3. Install dependencies.
4. Add your Sarvam API key to `.env`.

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

The script preserves user IDs, password hashes, sessions, password-reset records, login-throttle state, and linked GitHub identities. Keep the SQLite source and a separate backup until the migrated database has been verified. Never paste database URLs or credentials into chat or commit them to Git.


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
