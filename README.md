# BriefThread

**An evidence-first project-scoping workspace for freelancers**, initially focused on website-development requests.

- **Live application:** https://briefthread.onrender.com/
- **Source repository:** https://github.com/Venky-7866/Briefthread
- **Primary branch:** `main`

BriefThread helps a freelancer turn an ambiguous client request into a traceable, reviewable project brief. It preserves the client's original words, distinguishes confirmed evidence from uncertainty, explores scope interpretations, and requires human approval before client answers become approved scope.

> **Project status:** Hackathon MVP / functional prototype. It is not production-ready multi-tenant software. Use synthetic, non-sensitive messages for judging.

## 1. Product workflow

1. Paste and preserve the original client request.
2. Analyse it into source-linked confirmed wording, ambiguous wording, missing decisions and candidate conflicts.
3. Reject a proposed confirmed requirement unless its claim matches an exact source quote, including letter case.
4. Compare three deterministic interpretations of website ordering: enquiry, manual order request and full checkout.
5. Map each interpretation to deliverables, dependencies and effort using the website-project rule library.
6. Share clarification questions through a random client link.
7. Let the client select a proposed interpretation or provide another answer. Client answers remain pending.
8. Refresh client replies in the freelancer workspace, then explicitly review and approve or reject each pending answer.
9. Activate only the selected branch's dependent questions after freelancer approval; unselected branch questions are retired.
10. Let the freelancer edit or remove poor clarification suggestions. Reopening a decision retires the previous branch and preserves its versioned history.
11. Generate an editable brief from source evidence and approved decisions, including the selected branch's acceptance criteria. Unresolved items remain open or marked **To be confirmed**.

### Scope history and impact comparison

A chronological client-message timeline preserves each submitted answer and timestamp across clarification questions. Each decision receipt preserves the client response, the freelancer-approved choice, timestamps and prior decision versions. When a deterministic interpretation changes, the receipt compares the previous approved option with the current one and lists added or removed deliverables, dependencies and acceptance criteria, plus any effort-level change. Custom or unmapped answers are marked for manual comparison rather than guessed.

### Selected-message Chrome extension (prototype)

A Manifest V3 extension is included in `browser-extension/`. It uses only `activeTab`, `scripting` and `clipboardWrite`; it has no website host permissions, background worker, remote code or network request. The user selects text on the active page, captures it into the popup, reviews/edits it, then explicitly copies it and pastes it into BriefThread. It never submits a message automatically.

To try it in Chrome:

1. Open `chrome://extensions` and enable Developer mode.
2. Choose **Load unpacked** and select the repository's `browser-extension` folder.
3. Select text on a page, open the extension, choose **Capture selected text**, review it, then choose **Copy text**.
4. Open BriefThread and paste the text manually.

This is a local unpacked prototype, not a published Chrome Web Store extension.

## 2. Architecture and technology

| Layer | Implementation |
|---|---|
| Frontend | HTML, CSS and vanilla JavaScript |
| Backend | Python and FastAPI |
| AI integration | Provider-neutral JSON completion interface; OpenRouter adapter |
| Validation | Pydantic and exact source-quote checks |
| Decision logic | Deterministic Python website-project rules and JSON data |
| Local/test storage | SQLite |
| Hosted storage | Optional Turso/libSQL when configured |
| Hosting | One Render Web Service serving frontend and backend |
| Automated tests | Pytest, Playwright browser regression, SQLite migration tests and GitHub Actions |

The frontend and API are served from the same FastAPI application. Playwright is installed in CI as a test-only dependency and is intentionally excluded from production `requirements.txt`.

### Data and AI flow

- AI analysis is requested through the OpenRouter API. The configured model defaults to `openai/gpt-4o-mini`; deployments can override it with `OPENROUTER_MODEL`.
- When OpenRouter is configured, the pasted client message is sent to the selected model provider for analysis. This is a third-party data flow. Do not paste confidential client information; use synthetic/sample messages for judging.
- The OpenRouter API key is used by the backend only. Never put it in frontend code, screenshots, commits or public demo content.
- If OpenRouter is unavailable or returns unusable output, the clearly labelled manual fallback preserves the original message and does not make AI-confirmed claims.
- No external client-message dataset is used. Judging demonstrations should use synthetic/sample messages.
- The interface loads DM Sans and Manrope from Google Fonts.
- The project uses FastAPI, Pydantic, HTTPX, SQLite or the optional Turso/libSQL backend, and standard browser HTML/CSS/JavaScript. Review the applicable package licences for the dependency versions used in the build.

## 3. Product boundaries and competition integrity

- AI output is a proposal, not ground truth.
- Only exact source-grounded wording is classified as confirmed; alternative interpretations are presented as possibilities.
- Deterministic rules map the selected website-ordering interpretation to scope impacts.
- Client answers are never approved automatically. Only freelancer-approved decisions enter the approved scope in the generated brief.
- Decision receipts record the client response, freelancer review actor, status and version.
- Poor suggested questions can be edited or removed; reopening an approved branch retires its old dependent questions while preserving history.
- Freelancer-only project actions require the owner token. Client links use revocable random bearer tokens; replacing a link invalidates the previous one.
- This MVP focuses on website-development scoping. It is not a CRM, invoicing, contract-signing or autonomous messaging platform. It does not monitor inboxes or send messages.
- The project uses synthetic judging data. Do not claim production readiness, production-scale security, or unperformed user testing.

## 4. Security and known limitations

- Freelancer access and client share links use high-entropy random bearer tokens; only token hashes are stored in the database.
- Client links can be rotated. Share pages and API responses are sent with `no-store` and a strict referrer policy.
- The server sets a restrictive Content Security Policy and standard browser security headers, and rejects mutating API request bodies larger than 128 KiB.
- Dynamic text is escaped before it is inserted into HTML; text-only DOM updates use `textContent`.
- There is no distributed/per-IP rate limiting, account recovery across devices, or self-service data deletion in this hackathon MVP.
- The latest project can be restored in the same browser while its owner token remains in browser storage. Clearing that storage can remove owner access; there is no cross-device recovery.
- Local SQLite durability depends on the host filesystem. Render Free services have an ephemeral filesystem. Configure Turso/libSQL for hosted durable storage; even a successful connection is not a backup or availability guarantee.
- No load test, formal penetration test, multi-region failover test or disaster-recovery exercise is claimed.

## 5. Local development

Use Python 3.12 and Node.js 24.

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

Add your OpenRouter key to the local, untracked `.env` file if you want to test live AI analysis. The application can run its manual fallback without a model key. Local development uses SQLite at `DATABASE_PATH` (default configured in `.env.example`).

### Environment variables

| Variable | Purpose |
|---|---|
| `OPENROUTER_API_KEY` | Secret API key for server-side model requests |
| `OPENROUTER_MODEL` | OpenRouter model identifier; default `openai/gpt-4o-mini` |
| `OPENROUTER_SITE_URL` | Optional OpenRouter app URL metadata |
| `OPENROUTER_APP_NAME` | Optional app name metadata; default `BriefThread` |
| `DATABASE_PATH` | Local SQLite file path |
| `TURSO_DATABASE_URL` | Optional hosted Turso/libSQL database URL |
| `TURSO_AUTH_TOKEN` | Optional hosted Turso/libSQL authentication token |

Keep real secrets in environment variables or an untracked local `.env`; never commit them.

## 6. Deployment (Render)

The repository includes `render.yaml` for a single Render Web Service.

1. Create or connect a Render Web Service from `Venky-7866/Briefthread`.
2. Deploy the `main` branch.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
5. Configure `OPENROUTER_API_KEY` as a secret if live AI analysis is required.
6. For durable hosted storage, configure **both** `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`. The application health response reports the active `storage_mode`.
7. Deploy and check `/api/health`, then complete the synthetic bakery workflow below.

**Storage warning:** Render Free web services have an ephemeral filesystem and cannot attach persistent disks. A local SQLite database may be lost when the service spins down, restarts or redeploys. Do not promise that locally stored projects survive those events. Use Turso/libSQL (or a hosting/database plan with persistent storage) when data must survive service restarts. A `turso_libsql` health result confirms the connection is reachable at that time; it is not a backup, disaster-recovery or uptime guarantee.

## 7. Automated verification

Install the test-only browser dependency and Chromium:

```bash
python -m pip install -r requirements.txt
python -m pip install "playwright>=1.56,<2.0"
python -m playwright install chromium
python -m compileall -q backend tests
pytest -q
python -m pip install pip-audit
pip-audit -r requirements.txt
node --check frontend/app.js
node --check frontend/client.js
node --check browser-extension/popup.js
```

GitHub Actions installs Playwright separately as a test-only dependency, then runs compile, pytest, dependency-audit and JavaScript syntax checks on pushes and pull requests to `main`. The workflow installs Chromium with system dependencies on its Ubuntu runner.

### What the Chromium end-to-end test proves

`tests/test_browser_e2e.py` starts a temporary local FastAPI server with an isolated SQLite database and launches Chromium. It deliberately runs without an OpenRouter key, so it tests the clearly labelled manual-fallback workflow rather than claiming to test live model quality.

The browser test exercises this journey through the actual browser UI:

1. Create a bakery project from an entered client request.
2. Verify the original request is preserved and a deterministic ordering interpretation is shown.
3. Create and open the client response link in a second browser page.
4. Submit a selected interpretation and supporting client text.
5. Verify the response remains pending until the freelancer explicitly refreshes and approves it.
6. Verify approval creates the correct branch-specific follow-up questions.
7. Verify the client sees only the active follow-up questions for the approved branch.
8. Refresh and inspect the editable project brief.
9. Reload the freelancer browser and verify the latest project is restored using its browser-held owner token.
10. Fail the test on uncaught browser JavaScript exceptions.

This validates local browser interaction and the manual fallback. It does **not** prove live OpenRouter model quality, external network reliability, production traffic capacity or the current state of the deployed Render service.

### Backend test coverage

The pytest suite includes tests for:

- Project creation and exact original-message preservation.
- Freelancer-token access control and client share-link revocation.
- Pending client answers, approval/rejection and duplicate-submission prevention.
- Branch activation, reopening, retirement and versioned decision history.
- Deterministic scope mapping and exact source-evidence checks.
- Manual fallback when the model provider is unavailable or returns malformed data.
- Database migration and Turso/libSQL connection compatibility.
- Security headers, no-store responses and oversized request rejection.
- Minimal browser-extension permissions and the absence of network calls from the extension popup.

Backend tests use isolated temporary databases and controlled provider responses where needed. They are regression tests, not penetration or load tests.

## 8. Deployed-service smoke-test checklist

Perform these checks against the actual Render URL using synthetic, non-sensitive content. Record the date, service version/commit where available, result and any failure. Do not state that a check passed unless it was actually completed.

- [ ] Open `/api/health`; confirm `status=ok`, `database=connected`, and record `storage_mode`.
- [ ] Create a project using a synthetic bakery message.
- [ ] Confirm the original request is preserved and the fallback or AI mode is labelled accurately.
- [ ] Open the client link in a separate browser session.
- [ ] Submit a client answer and verify it remains pending.
- [ ] Return to the freelancer session, refresh client replies, and approve the answer.
- [ ] Confirm only the chosen branch's follow-up questions activate.
- [ ] Refresh the brief and confirm approved decisions are included while unresolved decisions remain marked for confirmation.
- [ ] Reopen a decision and confirm the earlier version remains in the history.
- [ ] Rotate the client link and confirm the old link is invalid.
- [ ] Restart/redeploy the service where practical and verify database persistence again.

A successful automated local test is not evidence that each deployed-service checklist item has passed.

## 9. User feedback evidence

Where reasonably available, ask people who did not build BriefThread to complete the bakery scenario without coaching. Record the participant role (not unnecessary personal details), scenario, completion outcome, points of confusion, observed defects and changes made. Keep unsuccessful attempts and limitations visible. Do not fabricate participants, quotes, usage metrics or positive feedback.

## 10. Repository structure

```text
Briefthread/
├── .github/workflows/   # CI workflow
├── backend/             # FastAPI application and domain logic
├── browser-extension/   # Selected-text Chrome extension prototype
├── frontend/            # HTML, CSS and browser JavaScript
├── tests/               # Backend and browser regression tests
├── .env.example         # Safe environment-variable template
├── .gitignore
├── README.md            # Project, architecture, setup, deployment and verification guide
├── render.yaml          # Render service configuration
└── requirements.txt     # Production Python dependencies
```

