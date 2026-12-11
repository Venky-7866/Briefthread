"""Real-browser regression test for the Round 2 bakery decision workflow.

This test intentionally runs without an OpenRouter key. It verifies the honest
manual-fallback path and the complete browser interaction across freelancer and
client pages; it does not claim to test live model quality or the hosted service.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
BAKERY_MESSAGE = (
    "Please build a bakery website with a product catalogue and let customers "
    "order online. The bakery will supply product photos and descriptions. "
    "We also need a contact page."
)


def _free_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_server(process: subprocess.Popen, url: str, log_path: Path) -> None:
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(
                "BriefThread server exited before becoming ready.\n"
                + log_path.read_text(encoding="utf-8", errors="replace")
            )
        try:
            with urlopen(url, timeout=1) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if response.status == 200 and payload.get("database") == "connected":
                    return
        except (OSError, URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(0.25)
    raise AssertionError(
        "BriefThread server did not become ready.\n"
        + log_path.read_text(encoding="utf-8", errors="replace")
    )


def test_bakery_request_runs_end_to_end_in_real_browser(tmp_path: Path) -> None:
    """Exercise intake, client response, owner review, branch activation and brief."""
    port = _free_local_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["DATABASE_PATH"] = str(tmp_path / "briefthread-e2e.sqlite3")
    env["PYTHONPATH"] = str(ROOT)
    # Ensure this is a real, clearly-labelled manual fallback, not a hidden mock.
    for key in ("OPENROUTER_API_KEY", "TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN"):
        env.pop(key, None)

    log_path = tmp_path / "uvicorn.log"
    with log_path.open("w", encoding="utf-8") as server_log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            cwd=tmp_path,
            env=env,
            stdout=server_log,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_for_server(process, base_url + "/api/health", log_path)

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                context = browser.new_context()
                owner_page = context.new_page()
                client_page = context.new_page()
                page_errors: list[str] = []
                owner_page.on("pageerror", lambda error: page_errors.append(str(error)))
                client_page.on("pageerror", lambda error: page_errors.append(str(error)))

                try:
                    response = owner_page.goto(base_url, wait_until="domcontentloaded")
                    assert response is not None and response.status == 200
                    owner_page.locator("#projectTitle").fill("Bakery website")
                    owner_page.locator("#clientMessage").fill(BAKERY_MESSAGE)
                    owner_page.locator("#analyseBtn").click()

                    owner_page.locator("#workspace").wait_for(state="visible", timeout=15000)
                    assert "Manual fallback" in owner_page.locator("#summaryCard").inner_text()
                    assert owner_page.locator("#originalMessageText").text_content() == BAKERY_MESSAGE
                    assert owner_page.locator(".interpretation-card").count() >= 1

                    # Create the client link from the freelancer's project.
                    owner_page.locator("#shareBtn").click()
                    share_url = owner_page.locator("#shareUrlOutput").input_value()
                    assert share_url.startswith(base_url + "/share/")

                    # A second browser page acts as the external client.
                    client_response = client_page.goto(share_url, wait_until="domcontentloaded")
                    assert client_response is not None and client_response.status == 200
                    client_page.locator("#clientQuestions [data-question-card]").first.wait_for(
                        state="visible", timeout=10000
                    )
                    client_page.locator("#clientName").fill("Bakery owner")
                    client_page.locator(
                        'input[type="radio"][value^="B — Manual order request"]'
                    ).check(force=True)
                    client_page.locator(
                        "#clientQuestions [data-question-card] textarea"
                    ).first.fill("Please keep order confirmation manual; do not add online payments.")
                    client_page.locator("#sendAnswers").click()
                    client_page.locator("#clientSuccess").wait_for(state="visible", timeout=10000)
                    assert "pending" in client_page.locator("#clientSuccess").inner_text().lower()

                    # The freelancer explicitly refreshes; answers are never silently approved.
                    owner_page.locator("#refreshProject").click()
                    owner_page.locator(".edit-answer").wait_for(state="visible", timeout=10000)
                    assert owner_page.get_by_role("button", name="Approve answer").is_visible()
                    owner_page.get_by_role("button", name="Approve answer").click()

                    owner_page.locator("#receiptList").get_by_text(
                        "APPROVED BY FREELANCER"
                    ).wait_for(state="visible", timeout=10000)
                    assert owner_page.locator(".freelancer-question").count() >= 4

                    # The approved branch produces the correct editable brief.
                    owner_page.locator("#refreshBrief").click()
                    owner_page.wait_for_function(
                        "() => document.querySelector('#briefOutput').value.includes('B — Manual order request')",
                        timeout=10000,
                    )
                    brief = owner_page.locator("#briefOutput").input_value()
                    assert "To be confirmed" in brief
                    assert "online payments" in brief.lower()

                    # A normal reload restores the latest project in the same browser.
                    owner_page.reload(wait_until="domcontentloaded")
                    owner_page.locator("#workspace").wait_for(state="visible", timeout=10000)
                    owner_page.wait_for_function(
                        "() => document.querySelector('#workspaceNotice').textContent.includes('restored from this browser')",
                        timeout=10000,
                    )
                    owner_page.wait_for_function(
                        "() => document.querySelector('#briefOutput').value.includes('B — Manual order request')",
                        timeout=10000,
                    )
                    assert owner_page.locator("#originalMessageText").text_content() == BAKERY_MESSAGE

                    # The client sees only follow-ups for the approved manual-order branch.
                    client_page.reload(wait_until="domcontentloaded")
                    client_page.locator("#clientQuestions [data-question-card]").first.wait_for(
                        state="visible", timeout=10000
                    )
                    client_questions = client_page.locator("#clientQuestions").inner_text().lower()
                    assert "payment provider" not in client_questions
                    assert "manually confirm" in client_questions

                    assert not page_errors, "Browser JavaScript errors: " + "; ".join(page_errors)
                finally:
                    browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
