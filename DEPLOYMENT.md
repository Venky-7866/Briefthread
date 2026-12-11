# BriefThread deployment

## Round 2 technology choices

- Web application: one Render Web Service running Python and FastAPI, serving the HTML/CSS/JavaScript frontend and API from the same origin.
- Database: SQLite, matching the submitted Round 1 architecture. The application uses the SQLite file at `DATABASE_PATH` or its default path.
- LLM adapter: the analysis layer uses a provider-neutral JSON completion interface. OpenRouter is the current concrete adapter, and its API key is used only by the backend.

## Render setup

1. Create a Render Web Service from `Venky-7866/Briefthread`.
2. Select the `main` branch after the Round 2 pull request has been reviewed and merged.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
5. Set environment variables:
   - `OPENROUTER_API_KEY`: your OpenRouter key (secret).
   - `OPENROUTER_MODEL`: a model available to your OpenRouter account.
   - `APP_BASE_URL`: the actual public Render URL.
   - `OPENROUTER_SITE_URL`: the actual public Render URL.
   - `DATABASE_PATH`: optional SQLite file path; otherwise the application default is used.
6. Deploy and test `/api/health`, then complete the bakery workflow using a non-sensitive sample request.

## Local development

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

Add the OpenRouter key to the local, untracked `.env` file. The application uses SQLite; it does not require Neon, PostgreSQL, or a separate database service. The provider-neutral interface keeps the analysis layer independent from the current OpenRouter adapter.

## Storage note

SQLite matches the architecture in the Round 1 proposal. Before using a hosting environment for persistent client work, verify that its filesystem retains the configured SQLite file across restarts and redeployments. The judging demo should use synthetic messages and should not be described as a production multi-tenant service.

## Privacy and competition integrity

- Keep the OpenRouter key out of frontend files, screenshots, commits and public demo content.
- The intake page explains that pasted messages are sent to OpenRouter for analysis. Use synthetic/sample client messages in judging.
- AI findings remain proposals; exact evidence is checked before a statement can be labelled confirmed.
- Freelancer-only project reads, answer review and brief access require the one-time owner token. Client links are random bearer links; the freelancer can replace a link to invalidate the previous one.
- If the model provider is unavailable, the app switches to a clearly labelled manual fallback. It does not invent AI-confirmed requirements.
- This is a hackathon MVP, not production-ready multi-tenant software. Rate limiting, account recovery, data deletion controls and a fuller audit log remain outside the Round 2 scope. Do not claim production security.
