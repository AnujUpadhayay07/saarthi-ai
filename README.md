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

The script preserves user IDs, password hashes, sessions, and password-reset records. Keep the SQLite source and a separate backup until the migrated database has been verified. Never paste database URLs or credentials into chat or commit them to Git.
