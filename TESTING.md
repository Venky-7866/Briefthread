# BriefThread verification and evidence

This document describes the checks that can be reproduced from the repository. It distinguishes automated local checks from manual checks that must be performed against the deployed service. A passing test suite is not a claim of production readiness.

## Run the automated checks

Use Python 3.12 and Node.js 24.

```bash
python -m pip install -r requirements.txt
python -m pip install "playwright>=1.56,<2.0"  # test-only dependency
python -m playwright install chromium
python -m compileall -q backend tests
pytest -q
python -m pip install pip-audit
pip-audit -r requirements.txt
node --check frontend/app.js
node --check frontend/client.js
node --check browser-extension/popup.js
```

GitHub Actions installs Playwright separately as a test-only dependency, then runs the same compile, pytest, dependency-audit and JavaScript syntax checks on pushes and pull requests to `main`. Playwright is intentionally excluded from the production `requirements.txt` so Render does not install browser-test tooling. GitHub Actions uses `python -m playwright install --with-deps chromium` on its Ubuntu runner.

## What the browser test proves

`tests/test_browser_e2e.py` starts a temporary local FastAPI server with an isolated SQLite database and launches Chromium. It deliberately runs without an OpenRouter key, so it verifies the clearly labelled manual-fallback workflow rather than pretending to test a live model.

The test exercises this journey through the actual browser UI:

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

This test validates local browser interaction and the manual fallback. It does **not** prove live OpenRouter model quality, external network reliability, production traffic capacity, or the state of the deployed Render service.

## Automated backend coverage

The existing pytest suite includes tests for:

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

## Deployed-service smoke test

Perform this checklist against the actual Render URL using synthetic, non-sensitive content. Record the date, service version/commit where available, result, and any failure. Do not state that a check passed unless someone actually completed it.

- [ ] Open `/api/health`; confirm `status=ok`, `database=connected`, and record `storage_mode`.
- [ ] Create a project using the synthetic bakery message.
- [ ] Confirm the original request is preserved and the fallback or AI mode is labelled accurately.
- [ ] Open the client link in a separate browser session.
- [ ] Submit a client answer and verify it remains pending.
- [ ] Return to the freelancer session, refresh client replies, and approve the answer.
- [ ] Confirm only the chosen branch's follow-up questions activate.
- [ ] Refresh the brief and confirm approved decisions are included while unresolved decisions remain marked for confirmation.
- [ ] Reopen a decision and confirm the earlier version remains in the history.
- [ ] Rotate the client link and confirm the old link is invalid.
- [ ] Restart/redeploy the service where practical and verify database persistence again.

A `turso_libsql` health result is evidence that the hosted Turso connection is configured and reachable at the time of the check. It is not a backup, disaster-recovery or availability guarantee.

## User feedback evidence

Where reasonably available, ask people who did not build BriefThread to complete the bakery scenario without coaching. Record the participant role (not unnecessary personal details), scenario, completion outcome, points of confusion, observed defects and changes made. Keep unsuccessful attempts and limitations visible; do not fabricate participants, quotes, usage metrics or positive feedback.

## Known limits

- The automated Chromium scenario tests the manual fallback and deterministic website decision branch, not live LLM quality.
- No load test, formal penetration test, multi-region failover test or disaster-recovery exercise is claimed.
- The hackathon MVP has no account recovery, self-service deletion or distributed rate limiter.
- Owner access depends on the browser-held owner token; clearing browser storage can remove access from that browser.
- The Chrome extension is a local unpacked prototype. Text is reviewed and copied manually; it does not scrape inboxes or submit messages to BriefThread.
- Do not use confidential client content in judging. When OpenRouter is configured, the pasted message is sent to the selected model provider for analysis. The model, API, external services and dependencies must be disclosed in the competition submission.
