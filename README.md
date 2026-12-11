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
8. Refresh client replies in the freelancer workspace, then review and approve or reject each pending answer explicitly.
9. Activate only the selected branch's dependent questions after freelancer approval; unselected branch questions are retired.
10. Let the freelancer edit or remove poor clarification suggestions. Reopening a decision retires the previous branch and preserves its versioned history.
11. Generate an editable brief from source evidence and approved decisions, including the selected branch's acceptance criteria. Unresolved items remain open or marked "To be confirmed".

## Selected-message Chrome extension (prototype)

A Manifest V3 extension lives in `browser-extension/`. It uses only `activeTab`, `scripting` and `clipboardWrite`; it has no website host permissions, background worker, remote code or network request. The user selects text on the active page, captures it into the popup, reviews/edits it, then explicitly copies it and pastes it into BriefThread. It never submits a message automatically.

To try it in Chrome:
1. Open `chrome://extensions` and enable Developer mode.
2. Choose **Load unpacked** and select the repository's `browser-extension` folder.
3. Select text on a page, open the extension, choose **Capture selected text**, review it, then choose **Copy text**.
4. Open BriefThread and paste the text manually.

This is a local prototype, not a published Chrome Web Store extension.

## Stack

- Frontend: HTML, CSS and vanilla JavaScript
- Backend: Python and FastAPI
- LLM integration: provider-neutral JSON completion interface; OpenRouter is the configured adapter (server-side only)
- Validation: Pydantic and exact source-quote checks
- Decision logic: deterministic Python website-project rules and JSON data
- Storage: SQLite for local development and automated tests; optional Turso/libSQL for hosted durable storage when configured (verify the live health endpoint).
- Hosting: one Render Web Service for the frontend and backend
- Tests: Pytest, Playwright browser regression, SQLite migration tests and GitHub Actions (Playwright is CI/test-only, not a production dependency)

## Scope revision trace

A chronological client message timeline preserves each submitted answer and timestamp across clarification questions. Each decision receipt preserves the client response, the freelancer-approved choice, timestamps and prior decision versions. When a deterministic interpretation is changed, the receipt now compares the previous approved option with the current one and lists added or removed deliverables, dependencies and acceptance criteria, plus any effort-level change. Custom or unmapped answers are explicitly marked for manual comparison instead of being guessed.

## Third-party components and data disclosure

- AI analysis is requested through the OpenRouter API. The configured model defaults to `openai/gpt-4o-mini`; deployments can override it with `OPENROUTER_MODEL`.
- When OpenRouter is configured, the pasted client message is sent to the selected model provider for analysis. This third-party data flow is disclosed here and in [TESTING.md](TESTING.md); the intake UI does not currently display the former long-form privacy paragraph. Use synthetic messages for judging and never paste confidential client information.
- The interface loads DM Sans and Manrope from Google Fonts.
- No external client-message dataset is used. Use synthetic/sample messages for the judging demo.
- The project uses FastAPI, Pydantic, HTTPX, SQLite or the optional Turso/libSQL backend, and standard browser HTML/CSS/JavaScript. The applicable package licences should be reviewed with the dependency versions installed for the final build.

## Security and known limitations

- Freelancer access and client share links use high-entropy random bearer tokens; only token hashes are stored in the database.
- Client links can be rotated. Share pages and API responses are sent with `no-store` and a strict referrer policy.
- The server sets a restrictive Content Security Policy and standard browser security headers, and rejects mutating API request bodies larger than 128 KiB.
- Dynamic text is escaped before it is inserted into HTML; text-only DOM updates use `textContent`.
- There is no distributed/per-IP rate limiting, account recovery across devices, or self-service data deletion in this hackathon MVP. The latest project can be restored in the same browser while its owner token remains in browser storage; clearing that storage can still remove access. Do not treat it as a production multi-tenant service.
- Hosted deployments should use the optional Turso/libSQL configuration or another durable database. Local SQLite durability depends on the host filesystem; Render Free services have an ephemeral filesystem.

## Verification and evidence

See [TESTING.md](TESTING.md) for reproducible local checks, the Chromium end-to-end workflow test, backend coverage, deployed-service smoke-test steps and known testing limits. The automated browser scenario uses the clearly labelled manual fallback; it does not claim to validate live model quality or hosted uptime.

## Local setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

Add your OpenRouter key to the local, untracked `.env` file. The app uses SQLite at `DATABASE_PATH`; the Round 2 demo does not require an external database.

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md). Deploy the `main` branch as one Render Web Service using the same FastAPI app for the frontend and backend.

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
