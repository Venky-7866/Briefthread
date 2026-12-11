# BriefThread deployment

## Chosen deployment

- Render Web Service: serves the FastAPI backend and the HTML/CSS/JavaScript frontend from one origin.
- Neon PostgreSQL: persistent hosted database. Set its connection string as Render's `DATABASE_URL`.
- OpenRouter: model API called only by the backend. Set `OPENROUTER_API_KEY` as a secret environment variable in Render.

This avoids a separate frontend deployment and avoids relying on Render's ephemeral local filesystem for project data.

## Render setup

1. Create a Render Web Service from `Venky-7866/Briefthread`.
2. Choose the repository's `main` branch and Python runtime.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
5. Add environment variables:
   - `OPENROUTER_API_KEY`: your OpenRouter key (secret).
   - `OPENROUTER_MODEL`: a model available to your OpenRouter account.
   - `DATABASE_URL`: Neon PostgreSQL connection string (secret).
   - `APP_BASE_URL`: your actual Render URL.
   - `OPENROUTER_SITE_URL`: your actual Render URL.
6. Deploy and test `/api/health`, then test the complete workflow using a non-sensitive sample request.

## Neon database

Create a PostgreSQL project in Neon and copy its connection string. Store it only in Render's environment settings and in your local untracked `.env` file. Never commit it.

## Local development

```powershell
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

Without `DATABASE_URL`, local development uses SQLite. With `DATABASE_URL`, the same application uses PostgreSQL.

## Competition integrity and security

- The OpenRouter key must never appear in browser JavaScript, HTML, screenshots, commits or the public demo.
- Use synthetic/sample client messages in judging; do not upload confidential client data.
- This is a hackathon MVP, not a production-ready multi-tenant service. Project owner authentication/authorization, rate limiting, deletion controls and a fuller audit log must be added before handling real client work.
- Do not claim the app is production-secure or that AI findings are guaranteed correct. Human review remains mandatory.
