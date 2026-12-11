# BriefThread deployment

## Round 2 technology choices

- Web application: one Render Web Service running Python and FastAPI, serving the HTML/CSS/JavaScript frontend and API from the same origin.
- Database: SQLite, matching the submitted Round 1 architecture. The application uses the SQLite file at `DATABASE_PATH` or its default path.
- LLM adapter: the analysis layer uses a provider-neutral JSON completion interface. OpenRouter is the current concrete adapter, and its API key is used only by the backend.

## Render setup

1. Create a Render Web Service from `Venky-7866/Briefthread`.
2. Select the `main` branch.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
5. Set environment variables:
   - `OPENROUTER_API_KEY`: your OpenRouter key (secret).
   - `OPENROUTER_MODEL`: a model available to your OpenRouter account.
   - `OPENROUTER_SITE_URL`: optional metadata URL; leave unset until the actual public hostname is known.
   - `DATABASE_PATH`: optional SQLite file path; otherwise the application default is used.
6. Deploy and test `/api/health`, then complete the bakery workflow using a non-sensitive sample request.

## Storage on Render

The app supports local SQLite for development and Turso/libSQL when both `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are configured. Set both values in the Render service environment to use the hosted database. The `/api/health` response reports `storage_mode` and checks that the database is reachable; it does not reveal credentials.

**Important for the current Free plan:** Render Free web services have an ephemeral filesystem. A local SQLite database can be lost when the service spins down, restarts, or redeploys. Free web services cannot attach persistent disks. For data that must survive those events, configure Turso/libSQL (or move to a hosting/database plan with persistent storage). Do not promise judges that locally stored projects will survive a service restart unless the health endpoint reports `turso_libsql`.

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
- When OpenRouter is configured, pasted client messages are sent to the selected model provider for analysis. This third-party data flow is disclosed in `README.md` and `TESTING.md`; the intake UI does not currently display the former long-form privacy paragraph. Use synthetic/sample client messages in judging.
- AI findings remain proposals; exact evidence is checked before a statement can be labelled confirmed.
- Freelancer-only project reads, answer review and brief access require the one-time owner token. Client links are random bearer links; the freelancer can replace a link to invalidate the previous one.
- If the model provider is unavailable, the app switches to a clearly labelled manual fallback. It does not invent AI-confirmed requirements.
- This is a hackathon MVP, not production-ready multi-tenant software. Rate limiting, account recovery, data deletion controls and a fuller audit log remain outside the Round 2 scope. Do not claim production security.
