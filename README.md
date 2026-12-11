# BriefThread

An evidence-first project-scoping workspace for freelancers, initially focused on website-development requests.

## Round 2 core workflow

1. Paste and preserve the original client request.
2. Analyse the request into source-linked confirmed wording, ambiguous wording, missing decisions and candidate conflicts.
3. Reject a proposed confirmed requirement unless its claim matches an exact source quote, including letter case.
4. Compare the three deterministic interpretations of website ordering: enquiry, manual order request and full checkout.
5. Map each interpretation to deliverables, dependencies and effort using the website-project rule library.
6. Share clarification questions through a random client link.
7. Let the client select a proposed interpretation or provide another answer. Answers remain pending until the freelancer reviews them.
8. Activate only the selected branch's dependent questions after freelancer approval; unselected branch questions are retired.
9. Let the freelancer edit or remove poor clarification suggestions. Reopening a decision retires the previous branch and preserves its versioned history.
10. Generate an editable brief from source evidence and approved decisions, including the selected branch's acceptance criteria. Unresolved items remain open or marked "To be confirmed".

## Stack

- Frontend: HTML, CSS and vanilla JavaScript
- Backend: Python and FastAPI
- LLM integration: provider-neutral JSON completion interface; OpenRouter is the configured adapter (server-side only)
- Validation: Pydantic and exact source-quote checks
- Decision logic: deterministic Python website-project rules and JSON data
- Storage: SQLite, as selected in the Round 1 architecture
- Hosting: one Render Web Service for the frontend and backend
- Tests: Pytest, SQLite migration tests and GitHub Actions

## Local setup

\`\`\`powershell
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
\`\`\`

Add your OpenRouter key to the local, untracked `.env` file. The app uses SQLite at `DATABASE_PATH`; the Round 2 demo does not require an external database.

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md). The planned deployment is one Render Web Service using the same FastAPI app for the frontend and backend.

## Product boundaries and competition integrity

- AI output is a proposal, not ground truth. If OpenRouter is unavailable, a clearly labelled manual fallback preserves the original message and makes no AI-confirmed claims.
- Only exact source-grounded wording is classified as confirmed.
- Alternative interpretations are presented as possibilities; deterministic rules map their scope impacts.
- Client answers are never approved automatically.
- Only freelancer-approved decisions enter the approved scope in the brief.
- Decision receipts record the client response, freelancer review actor, status and version.
- Poor suggested questions can be edited or removed; reopening an approved branch retires its old dependent questions.
- Freelancer-only project actions require the owner token. Client links use revocable random tokens; replacing a link invalidates the previous one.
- This MVP focuses on website-development scoping. It is not a CRM, invoicing, contract-signing or autonomous messaging platform. It does not monitor inboxes.
- This is a hackathon MVP, not production-ready multi-tenant software. Use synthetic data for judging and do not claim production readiness.
