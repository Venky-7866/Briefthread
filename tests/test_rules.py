from backend.app.services.rules import (
    follow_up_questions_for_selection,
    map_website_impacts,
    question_priority,
)


def test_order_online_maps_three_distinct_scopes():
    result = map_website_impacts("Build a bakery website and let customers order online.", [])
    assert len(result) == 1
    options = result[0]["interpretations"]
    assert [item["label"] for item in options] == [
        "A — Enquiry only",
        "B — Manual order request",
        "C — Full online checkout",
    ]
    assert options[0]["effort"] == "low"
    assert options[2]["effort"] == "high"


def test_deterministic_mapping_preserves_exact_source_case():
    result = map_website_impacts("Customers should ORDER ONLINE today.", [])
    assert result[0]["phrase"] == "ORDER ONLINE"
    assert result[0]["phrase"] in result[0]["source_quote"]


def test_only_the_approved_branch_activates_its_follow_up_questions():
    enquiry = follow_up_questions_for_selection(
        "order online", "A — Enquiry only: Visitors submit an enquiry or contact form; no order is created."
    )
    manual = follow_up_questions_for_selection(
        "order online", "B — Manual order request: Visitors submit an order request and the business confirms it manually."
    )
    checkout = follow_up_questions_for_selection(
        "order online", "C — Full online checkout: Visitors use a cart and checkout flow."
    )
    assert len(enquiry) == 2
    assert len(manual) == 3
    assert len(checkout) == 4
    assert "payment provider" not in " ".join(q["prompt"] for q in enquiry).casefold()
    assert "payment provider" in " ".join(q["prompt"] for q in checkout).casefold()


def test_unrecognised_free_text_does_not_activate_a_prebuilt_branch():
    assert follow_up_questions_for_selection("order online", "Something different") == []


def test_question_priority_is_deterministic():
    assert question_priority({"prompt": "Which payment provider is required?"}) == "high"
    assert question_priority({"prompt": "Which product details should be shown?"}) == "medium"
    assert question_priority({"prompt": "Do you have a visual reference?"}) == "low"


def test_unmatched_ai_ambiguity_is_preserved():
    item = {
        "phrase": "modern design",
        "source_quote": "modern design",
        "why_it_matters": "Subjective",
        "interpretations": [],
    }
    result = map_website_impacts("We need a modern design.", [item])
    assert any(x["phrase"] == "modern design" for x in result)
