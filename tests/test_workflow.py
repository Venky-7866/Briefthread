import json
from pathlib import Path
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

from backend.app import database, main
from backend.app.services.rules import map_website_impacts


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "briefthread-test.db"))

    async def fake_analyse_message(message):
        ambiguous = map_website_impacts(message, [])
        questions = []
        for branch in ambiguous:
            questions.append({
                "prompt": f"What do you mean by “{branch['phrase']}”?",
                "rationale": branch["why_it_matters"],
                "options": [
                    option["label"] + ": " + option["meaning"]
                    for option in branch["interpretations"]
                ],
                "impact": "high",
            })
        return {
            "project_title": "Bakery website",
            "summary": "A bakery website request. This is only a candidate summary.",
            "confirmed": [],
            "ambiguous": ambiguous,
            "missing": [],
            "conflicts": [],
            "questions": questions,
        }

    monkeypatch.setattr(main, "analyse_message", fake_analyse_message)
    with TestClient(main.app) as client:
        yield client


def create_project(api_client, message="Build a bakery website and let customers order online."):
    response = api_client.post("/api/projects", json={"message": message})
    assert response.status_code == 200
    project = response.json()
    project["share_token"] = project["share_path"].split("/")[-1]
    return project


def submit_client_answer(api_client, share_token, question, answer):
    return api_client.post(
        f"/api/share/{share_token}/answers/{question['id']}",
        json={"client_name": "Bakery owner", "answer": answer},
    )


def approve_answer(api_client, project_id, owner_headers, question_id, answer_id, approved=True):
    response = api_client.post(
        f"/api/projects/{project_id}/answers/{answer_id}/review",
        headers=owner_headers,
        json={"approved": approved},
    )
    assert response.status_code == 200
    return response.json()


def test_round_two_branch_selection_and_owner_access(api_client):
    created = create_project(api_client)
    project_id = created["id"]
    share_token = created["share_token"]
    owner_headers = {"X-Owner-Token": created["owner_token"]}

    # Private endpoints must reject requests without the one-time owner token.
    assert api_client.get(f"/api/projects/{project_id}").status_code == 401
    assert api_client.get(f"/api/projects/{project_id}/brief").status_code == 401

    private = api_client.get(f"/api/projects/{project_id}", headers=owner_headers)
    assert private.status_code == 200
    assert "owner_token_hash" not in private.json()
    assert "share_token_hash" not in private.json()

    # Client sees the three candidate interpretations but cannot approve them.
    share = api_client.get(f"/api/share/{share_token}")
    assert share.status_code == 200
    root_question = share.json()["questions"][0]
    assert len(root_question["options"]) == 3
    selected = next(option for option in root_question["options"] if option.startswith("B — Manual order request"))
    submitted = submit_client_answer(api_client, share_token, root_question, selected)
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "pending_review"
    assert api_client.get(f"/api/share/{share_token}").json()["questions"] == []

    # No dependent questions become active until freelancer approval.
    pending = api_client.get(f"/api/projects/{project_id}", headers=owner_headers).json()
    assert len([q for q in pending["questions"] if q["active"]]) == 1
    answer = pending["questions"][0]["answers"][0]
    approved = approve_answer(api_client, project_id, owner_headers, root_question["id"], answer["id"])

    active_questions = [q for q in approved["questions"] if q["active"]]
    prompts = [q["prompt"] for q in active_questions]
    assert len(active_questions) == 4
    assert any("collect orders" in prompt for prompt in prompts)
    assert all("payment provider" not in prompt.casefold() for prompt in prompts)

    # Client sees only unanswered questions from the selected branch.
    active_client_questions = api_client.get(f"/api/share/{share_token}").json()["questions"]
    assert len(active_client_questions) == 3
    assert all("payment provider" not in q["prompt"].casefold() for q in active_client_questions)

    # Approval receipts retain client/source/version metadata.
    current = next(d for d in approved["decisions"] if d["question_id"] == root_question["id"])
    assert current["version"] == 1
    event = next(
        item for item in approved["decision_history"]
        if item["question_id"] == root_question["id"] and item["status"] == "approved"
    )
    assert event["client_name"] == "Bakery owner"
    assert event["submitted_answer"] == selected


def test_reopening_and_changing_branch_retires_irrelevant_followups(api_client):
    created = create_project(api_client)
    project_id = created["id"]
    share_token = created["share_token"]
    owner_headers = {"X-Owner-Token": created["owner_token"]}

    initial_question = api_client.get(f"/api/share/{share_token}").json()["questions"][0]
    manual_option = next(
        value for value in initial_question["options"]
        if value.startswith("B — Manual order request")
    )
    assert submit_client_answer(api_client, share_token, initial_question, manual_option).status_code == 200
    pending = api_client.get(f"/api/projects/{project_id}", headers=owner_headers).json()
    answer_id = pending["questions"][0]["answers"][0]["id"]
    approved = approve_answer(api_client, project_id, owner_headers, initial_question["id"], answer_id)

    old_branch_questions = [
        q for q in approved["questions"]
        if q.get("branch_label") == "B — Manual order request"
    ]
    assert len(old_branch_questions) == 3

    reopened_response = api_client.post(
        f"/api/projects/{project_id}/decisions/{initial_question['id']}/reopen",
        headers=owner_headers,
    )
    assert reopened_response.status_code == 200
    reopened = reopened_response.json()
    assert not any(d["question_id"] == initial_question["id"] for d in reopened["decisions"])
    assert all(
        not next(q for q in reopened["questions"] if q["id"] == old["id"])["active"]
        for old in old_branch_questions
    )
    assert len(api_client.get(f"/api/share/{share_token}").json()["questions"]) == 1

    # The client now chooses checkout. Only checkout dependencies are reactivated.
    client_root = api_client.get(f"/api/share/{share_token}").json()["questions"][0]
    checkout_option = next(
        value for value in client_root["options"]
        if value.startswith("C — Full online checkout")
    )
    assert submit_client_answer(api_client, share_token, client_root, checkout_option).status_code == 200
    pending_again = api_client.get(f"/api/projects/{project_id}", headers=owner_headers).json()
    parent_answer = next(q for q in pending_again["questions"] if q["id"] == initial_question["id"])["answers"][-1]
    changed = approve_answer(
        api_client, project_id, owner_headers, initial_question["id"], parent_answer["id"]
    )

    active = [q for q in changed["questions"] if q["active"]]
    assert len(active) == 5
    assert sum(q.get("branch_label") == "C — Full online checkout" for q in active) == 4
    assert all(
        not next(q for q in changed["questions"] if q["id"] == old["id"])["active"]
        for old in old_branch_questions
    )
    assert any("payment provider" in q["prompt"].casefold() for q in active)
    assert all("manual confirmation owner" not in q["prompt"].casefold() for q in active)

    latest = next(d for d in changed["decisions"] if d["question_id"] == initial_question["id"])
    assert latest["version"] == 3
    versions = [
        item for item in changed["decision_history"]
        if item["question_id"] == initial_question["id"]
    ]
    assert [(item["version"], item["status"]) for item in versions] == [
        (1, "approved"), (2, "reopened"), (3, "approved")
    ]


def test_client_share_link_is_revocable(api_client):
    created = create_project(api_client)
    project_id = created["id"]
    old_token = created["share_token"]
    owner_headers = {"X-Owner-Token": created["owner_token"]}

    assert api_client.get(f"/api/share/{old_token}").status_code == 200
    rotated = api_client.post(
        f"/api/projects/{project_id}/share-link/rotate",
        headers=owner_headers,
    )
    assert rotated.status_code == 200
    new_token = rotated.json()["share_path"].split("/")[-1]
    assert new_token != old_token
    assert api_client.get(f"/api/share/{old_token}").status_code == 404
    assert api_client.get(f"/api/share/{new_token}").status_code == 200


def test_client_cannot_submit_an_answer_twice_while_pending(api_client):
    created = create_project(api_client)
    question = api_client.get(f"/api/share/{created['share_token']}").json()["questions"][0]
    payload = {"client_name":"Client", "answer":"A — Enquiry only"}
    first = api_client.post(
        f"/api/share/{created['share_token']}/answers/{question['id']}",
        json=payload,
    )
    second = api_client.post(
        f"/api/share/{created['share_token']}/answers/{question['id']}",
        json=payload,
    )
    assert first.status_code == 200
    assert second.status_code == 409


def test_original_client_message_is_preserved_exactly(api_client):
    raw_message = "  Build a bakery website and let customers order online.  \n"
    created = create_project(api_client, raw_message)
    headers = {"X-Owner-Token": created["owner_token"]}
    project = api_client.get(
        f"/api/projects/{created['id']}",
        headers=headers,
    ).json()
    assert project["original_message"] == raw_message


def test_freelancer_can_edit_and_remove_a_question(api_client):
    created = create_project(api_client)
    project_id = created["id"]
    headers = {"X-Owner-Token": created["owner_token"]}
    project = api_client.get(f"/api/projects/{project_id}", headers=headers).json()
    question = project["questions"][0]

    edited = api_client.patch(
        f"/api/projects/{project_id}/questions/{question['id']}",
        headers=headers,
        json={
            "prompt":"Which ordering workflow should the bakery use?",
            "rationale":"This choice changes the work required.",
            "options":["A — Enquiry only","B — Manual order request","C — Full online checkout"],
            "impact":"high",
        },
    )
    assert edited.status_code == 200
    assert next(q for q in edited.json()["questions"] if q["id"] == question["id"])["prompt"] == "Which ordering workflow should the bakery use?"

    removed = api_client.delete(
        f"/api/projects/{project_id}/questions/{question['id']}",
        headers=headers,
    )
    assert removed.status_code == 200
    removed_question = next(q for q in removed.json()["questions"] if q["id"] == question["id"])
    assert removed_question["active"] == 0
    assert api_client.get(f"/api/share/{created['share_token']}").json()["questions"] == []


def test_editing_root_question_keeps_deterministic_branch_activation(api_client):
    created = create_project(api_client)
    project_id = created["id"]
    share_token = created["share_token"]
    owner_headers = {"X-Owner-Token": created["owner_token"]}
    project = api_client.get(f"/api/projects/{project_id}", headers=owner_headers).json()
    root = project["questions"][0]

    edited = api_client.patch(
        f"/api/projects/{project_id}/questions/{root['id']}",
        headers=owner_headers,
        json={
            "prompt": "Which customer ordering process should the bakery use?",
            "rationale": "The choice changes deliverables and effort.",
            "options": ["This client-edited list must not replace rule options."],
            "impact": "high",
        },
    )
    assert edited.status_code == 200
    client_question = api_client.get(f"/api/share/{share_token}").json()["questions"][0]
    assert client_question["prompt"] == "Which customer ordering process should the bakery use?"
    assert len(client_question["options"]) == 3
    assert client_question["options"][0].startswith("A — Enquiry only")

    manual = next(
        option for option in client_question["options"]
        if option.startswith("B — Manual order request")
    )
    assert submit_client_answer(api_client, share_token, client_question, manual).status_code == 200
    pending = api_client.get(f"/api/projects/{project_id}", headers=owner_headers).json()
    answer = next(q for q in pending["questions"] if q["id"] == root["id"])["answers"][0]
    approved = approve_answer(api_client, project_id, owner_headers, root["id"], answer["id"])
    active_children = [
        q for q in approved["questions"]
        if q["active"] and q.get("branch_phrase") == "order online"
        and q.get("branch_label") == "B — Manual order request"
    ]
    assert len(active_children) == 3


def test_ai_provider_failure_uses_transparent_manual_fallback_on_create_and_share(api_client, monkeypatch):
    async def provider_unavailable(message):
        raise main.AIProviderError("Provider is not available.")

    monkeypatch.setattr(main, "analyse_message", provider_unavailable)
    created = create_project(
        api_client,
        "Build a bakery website and let customers order online.",
    )
    owner_headers = {"X-Owner-Token": created["owner_token"]}
    project = api_client.get(
        f"/api/projects/{created['id']}",
        headers=owner_headers,
    ).json()
    assert project["analysis"]["analysis_mode"] == "manual_fallback"
    assert project["analysis"]["confirmed"] == []

    client_view = api_client.get(f"/api/share/{created['share_token']}").json()
    assert client_view["analysis_mode"] == "manual_fallback"
    assert "AI analysis was unavailable" in client_view["analysis_warning"]
    assert len(client_view["questions"][0]["options"]) == 3


def test_invalid_model_schema_uses_manual_fallback_instead_of_returning_502(api_client, monkeypatch):
    async def malformed_model_response(message):
        raise ValueError("Malformed model response.")

    monkeypatch.setattr(main, "analyse_message", malformed_model_response)
    response = api_client.post(
        "/api/projects",
        json={"message": "Build a bakery website and let customers order online."},
    )
    assert response.status_code == 200
    project = response.json()
    assert project["analysis"]["analysis_mode"] == "manual_fallback"
    assert project["analysis"]["confirmed"] == []


def test_security_headers_and_client_share_pages_are_protected(api_client):
    homepage = api_client.get("/")
    assert homepage.status_code == 200
    assert homepage.headers["x-content-type-options"] == "nosniff"
    assert homepage.headers["x-frame-options"] == "DENY"
    assert homepage.headers["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in homepage.headers["content-security-policy"]
    assert "script-src 'self'" in homepage.headers["content-security-policy"]

    share_page = api_client.get("/share/" + "a" * 43)
    assert share_page.status_code == 200
    assert share_page.headers["cache-control"] == "no-store"
    assert share_page.headers["referrer-policy"] == "no-referrer"
    share_api = api_client.get("/api/share/" + "a" * 43)
    assert share_api.headers["cache-control"] == "no-store"
    assert share_api.headers["referrer-policy"] == "no-referrer"


def test_oversized_api_request_is_rejected_before_project_creation(api_client):
    body = b'{"message":"' + b"x" * main.RequestProtectionMiddleware.MAX_API_BODY_BYTES + b'"}'
    response = api_client.post(
        "/api/projects",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert "128 KiB" in response.json()["detail"]


def test_health_endpoint_checks_database_and_reports_storage_mode(api_client):
    response = api_client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "connected"
    assert response.json()["storage_mode"] == "local_sqlite"


def test_selected_message_extension_has_minimal_permissions_and_no_host_access():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "browser-extension" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3
    assert set(manifest["permissions"]) == {"activeTab", "scripting", "clipboardWrite"}
    assert "host_permissions" not in manifest
    assert manifest["action"]["default_popup"] == "popup.html"

    popup_script = (root / "browser-extension" / "popup.js").read_text(encoding="utf-8")
    assert "chrome.scripting.executeScript" in popup_script
    assert "navigator.clipboard.writeText" in popup_script
    assert "fetch(" not in popup_script
    assert "XMLHttpRequest" not in popup_script
