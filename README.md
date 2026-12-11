# BriefThread

An evidence-first project-scoping workspace for freelancers, initially focused on website-development requests.

## Round 2 core workflow

1. Paste and preserve the original client request.
2. Analyse the request into confirmed wording, ambiguous wording, missing decisions and apparent conflicts.
3. Reject a proposed confirmed requirement unless its claim is copied verbatim from an exact source quote.
4. Compare plausible interpretations of high-impact phrases.
5. Map each interpretation to deliverables, dependencies and effort using deterministic website-project rules.
6. Share clarification questions with the client.
7. Keep client answers pending until the freelancer reviews and approves them.
8. Generate an editable brief from original evidence and approved decisions; keep unresolved items open.

## Stack

- Frontend: HTML, CSS and vanilla JavaScript
- Backend: Python and FastAPI
- AI: OpenRouter Chat Completions API (server-side only)
- Validation: Pydantic and exact source-span checks
- Local database: SQLite
- Hosted database: PostgreSQL via Neon
- Hosting: one Render Web Service for the frontend and backend
- Tests: Pytest and GitHub Actions

## Local setup

```powershell
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

Add your OpenRouter key to the local, untracked `.env` file. Without `DATABASE_URL`, the app uses SQLite locally. Set `DATABASE_URL` to use PostgreSQL.

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md). The intended deployment is Render + Neon PostgreSQL + OpenRouter.

## Product boundaries and competition integrity

- AI output is a proposal, not ground truth.
- Only exact source-grounded wording is classified as confirmed.
- Alternative interpretations are explicitly presented as possibilities.
- Client answers are never approved automatically.
- Only freelancer-approved decisions enter the approved-decisions section of the brief.
- This MVP focuses on website-development scoping. It is not a CRM, invoicing, contract-signing or autonomous messaging platform.
- The application is a hackathon MVP, not production-secure multi-tenant software. Use synthetic data for judging and do not claim production readiness.
