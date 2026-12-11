# BriefThread

An AI-assisted project-scoping workspace for freelancers. BriefThread turns a pasted client request into source-grounded requirements, alternative interpretations, prioritised clarification questions, reviewed client decisions, and an editable project brief.

## Round 2 MVP

- Paste and preserve the original client message.
- Analyse it through OpenRouter (server-side only).
- Validate every quoted source phrase against the original message.
- Show confirmed, ambiguous, missing, and conflicting information separately.
- Map interpretations to deliverables and dependencies using deterministic website-project rules.
- Create a shareable client clarification page.
- Keep client answers pending until the freelancer approves them.
- Compile the final brief from approved decisions only; unresolved items remain marked as pending.

## Stack

- Frontend: HTML, CSS, vanilla JavaScript
- Backend: Python, FastAPI
- AI: OpenRouter Chat Completions API
- Validation: Pydantic + exact source-span checks
- Persistence: SQLite
- Tests: Pytest

## Local setup

1. Create and activate a Python virtual environment.
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and set your OpenRouter key.
4. Run: `uvicorn backend.app.main:app --reload`
5. Open http://127.0.0.1:8000

Never commit `.env` or expose `OPENROUTER_API_KEY` in browser code. Configure the key as a secret environment variable on your deployment platform.

## Environment variables

- `OPENROUTER_API_KEY` (required for AI analysis)
- `OPENROUTER_MODEL` (default: `openai/gpt-4o-mini`)
- `OPENROUTER_SITE_URL` (optional)
- `OPENROUTER_APP_NAME` (optional)
- `DATABASE_PATH` (default: `briefthread.db`)
- `APP_BASE_URL` (optional; used to form share links)

## Important product rules

- AI output is a proposal, not ground truth.
- An item is shown as confirmed only when it has an exact source quote.
- Client answers are not approved automatically.
- Only freelancer-approved decisions may enter the final brief.
- This MVP is focused on website-development requests; it is not a CRM, contract-signing, or invoicing platform.
