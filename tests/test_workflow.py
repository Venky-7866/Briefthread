from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

from backend.app import database, main
from backend.app.services.rules import map_website_impacts


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "briefthread-test.db"))
    monkeypatch.setattr(database, "DATABASE_URL", "")

    async def fake_analyse_message(message):
        ambiguous = map_website_impacts(message, [])
        branch = ambiguous[0]
        question = {
            "prompt": f"What do you mean by “{branch['phrase']}”?",
            "rationale": branch["why_it_matters"],
            "options": [
                option["label"] + ": " + option["meaning"]
                for option in branch["interpretations"]
            ],
            "impact": "high",
        }
        return {
            "project_title": "Bakery website",
            "summary": "A bakery website request.",
            "confirmed": [],
            "ambiguous": ambiguous,
            "missing": [],
            "conflicts": [],
            "questions": [question],
        }

    monkeypatch.setattr(main, "analyse_message", fake_analyse_message)
    with TestClient(main.app) as client:
        yield client


def test_round_two_branch_approval_activates_only_matching_questions_and_link_is_revocable(api_client):
    created_response = api_client.post(
        "/api/projects",
        json={"message": "Build a bakery website and let customers order online."},
    )
    assert created_response.status_code == 200
    created = created_response.json()
    project_id = created["id"]
    owner_token = created["owner_token"]
    share_url = created["share_url"]
    share_token = urlparse(share_url).path.split("/")[-1]

    # Freelancer-only project and brief endpoints are not public.
    assert api_client.get(f"/api/projects/{project_id}").status_code == 401
    headers = {"X-Owner-Token": owner_token}
    private_project = api_client.get(f"/api/projects/{project_id}", headers=headers)
    assert private_project.status_code == 200
    assert "owner_token_hash" not in private_project.json()
    assert "share_token_hash" not in private_project.json()

    # The client sees the branch choices but cannot approve them.
    share_response = api_client.get(f"/api/share/{share_token}")
    assert share_response.status_code == 200
    branch_question = share_response.json()["questions"][0]
    selected_option = next(
        option for option in branch_question["options"]
        if option.startswith("B — Manual order request")
    )
    answer_response = api_client.post(
        f"/api/share/{share_token}/answers/{branch_question['id']}",
        json={"client_name": "Bakery owner", "answer": selected_option},
    )
    assert answer_response.status_code == 200
    assert api_client.get(f"/api/share/{share_token}").json()["questions"] == []

    # No branch dependencies are active until freelancer approval.
    pending_project = api_client.get(f"/api/projects/{project_id}", headers=headers).json()
    assert len(pending_project["questions"]) == 1
    answer_id = pending_project["questions"][0]["answers"][0]["id"]

    review_response = api_client.post(
        f"/api/projects/{project_id}/answers/{answer_id}/review",
        headers=headers,
        json={"approved": True},
    )
    assert review_response.status_code == 200
    approved_project = review_response.json()
    prompts = [question["prompt"] for question in approved_project["questions"]]
    assert len(prompts) == 4
    assert any("collect orders" in prompt for prompt in prompts)
    assert all("payment provider" not in prompt.casefold() for prompt in prompts)

    # The same client link now exposes only the selected branch's unanswered questions.
    active_questions = api_client.get(f"/api/share/{share_token}").json()["questions"]
    assert len(active_questions) == 3
    assert all("payment provider" not in question["prompt"].casefold() for question in active_questions)

    # Replacing the link invalidates the previous token immediately.
    rotate_response = api_client.post(
        f"/api/projects/{project_id}/share-link/rotate",
        headers=headers,
    )
    assert rotate_response.status_code == 200
    new_token = urlparse(rotate_response.json()["share_url"]).path.split("/")[-1]
    assert new_token != share_token
    assert api_client.get(f"/api/share/{share_token}").status_code == 404
    assert api_client.get(f"/api/share/{new_token}").status_code == 200


def test_public_client_cannot_submit_an_answer_twice(api_client):
    created = api_client.post(
        "/api/projects",
        json={"message": "Bakery website with online ordering."},
    ).json()
    share_token = urlparse(created["share_url"]).path.split("/")[-1]
    question = api_client.get(f"/api/share/{share_token}").json()["questions"][0]

    payload = {"client_name": "Client", "answer": "A — Enquiry only"}
    first = api_client.post(
        f"/api/share/{share_token}/answers/{question['id']}", json=payload
    )
    second = api_client.post(
        f"/api/share/{share_token}/answers/{question['id']}", json=payload
    )
    assert first.status_code == 200
    assert second.status_code == 409
