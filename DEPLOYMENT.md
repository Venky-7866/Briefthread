# BriefThread deployment

## Chosen Round 2 deployment

- Render Web Service: serves the FastAPI backend and the HTML/CSS/JavaScript frontend from one origin.
- SQLite: the Round 1 architecture selected SQLite for the focused hackathon MVP. No Neon project or external database is required for the planned demo.
- OpenRouter: model API called only by the backend. Set \`OPENROUTER_API_KEY\` as a secret environment variable in Render.

## Render setup

1. Create a Render Web Service from \`Venky-7866/Briefthread\`.
2. Choose the repository's \`main\` branch and Python runtime.
3. Build command: \`pip install -r requirements.txt\`.
4. Start command: \`uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT\`.
5. Set environment variables:
   - \`OPENROUTER_API_KEY\`: your OpenRouter key (secret).
   - \`OPENROUTER_MODEL\`: a model available to your OpenRouter account.
   - \`APP_BASE_URL\`: the actual public Render URL.
   - \`OPENROUTER_SITE_URL\`: the actual public Render URL.
   - \`DATABASE_PATH\`: optional SQLite file path; otherwise the application default is used.
6. Deploy and test \`/api/health\`, then test the complete bakery workflow using a non-sensitive sample request.

## Local development

\`\`\`powershell
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
\`\`\`

Without \`DATABASE_URL\`, local development and the planned Round 2 demo use SQLite. \`DATABASE_URL\` remains an optional adapter setting, not a required component of the submitted architecture.

## Competition integrity, privacy and security

- The OpenRouter key must never appear in browser JavaScript, HTML, screenshots, commits or the public demo.
- The intake page explains that pasted messages are sent to OpenRouter for analysis. Use synthetic/sample client messages in judging; do not upload confidential client data.
- The application preserves the original request. AI findings remain proposals; exact evidence is checked before a statement can be labelled confirmed.
- Freelancer-only project reads, answer review and brief access require the one-time owner token. Client links are random bearer links; the freelancer can replace a link to invalidate the previous one.
- If the model provider is unavailable, the app switches to a clearly labelled manual fallback. It does not invent AI-confirmed requirements.
- This is a hackathon MVP, not a production-ready multi-tenant service. Rate limiting, account recovery, data deletion controls and a fuller audit log remain outside the Round 2 scope. Do not claim production security.
