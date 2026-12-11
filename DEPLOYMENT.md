# Deployment checklist (Round 2)

## Render

1. Create a new Web Service from this repository.
2. Runtime: Python.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
5. Add the secret `OPENROUTER_API_KEY` in Render Environment. Never put its value in this repository.
6. Set `OPENROUTER_MODEL` to a model available to your OpenRouter account.
7. Add a persistent disk mounted at `/var/data`; set `DATABASE_PATH=/var/data/briefthread.db`.
8. Set `APP_BASE_URL` and `OPENROUTER_SITE_URL` to the deployed service URL.
9. Deploy, then verify `/api/health`, a real analysis, the client link, answer submission, manual approval and brief compilation.

## Local run

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Copy .env.example to .env and set OPENROUTER_API_KEY
uvicorn backend.app.main:app --reload
```

## Before public judging

This is a hackathon MVP scaffold, not a production-secure multi-tenant service. Before real client use, add freelancer authentication, authorisation on project-management endpoints, rate limiting, request-size controls, retention/deletion controls and robust audit logging. Keep the share URL private and do not place confidential client data into a model provider without permission.
