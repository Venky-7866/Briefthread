import asyncio

from backend.app.services import analyzer
from backend.app.services.analyzer import manual_fallback_analysis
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
    assert options[0]["acceptance_criteria"]
    assert options[1]["acceptance_criteria"]
    assert options[2]["acceptance_criteria"]
    assert options[0]["acceptance_criteria"] != options[2]["acceptance_criteria"]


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
    assert question_priority({"prompt": "What calendar date should the website be ready for?"}) == "high"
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


def test_manual_fallback_never_marks_unreviewed_text_as_confirmed():
    result = manual_fallback_analysis("Build a bakery website and let customers order online.")
    assert result["analysis_mode"] == "manual_fallback"
    assert result["confirmed"] == []
    assert "AI provider is unavailable" in result["summary"]
    assert len(result["ambiguous"][0]["interpretations"]) == 3
    assert result["questions"][0]["impact"] == "high"


def test_ai_confirmed_text_must_match_source_case_exactly(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        return {
            "project_title": "Bakery site",
            "summary": "A bakery website.",
            "confirmed": [{
                "text": "bakery",
                "source_quote": "Bakery",
                "explanation": "Candidate fact.",
                "status": "confirmed",
            }],
            "ambiguous": [],
            "missing": [],
            "conflicts": [],
            "questions": [],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message("Bakery website with a contact page."))
    assert result["confirmed"] == []
    assert any(item["text"] == "bakery" for item in result["missing"])


def test_rule_mapping_returns_an_exact_original_source_span():
    message = "Please build a bakery. Customers should ORDER ONLINE today."
    result = map_website_impacts(message, [])
    branch = result[0]
    assert message[branch["source_start"]:branch["source_end"]] == branch["source_quote"]
    assert message[branch["source_start"]:branch["source_end"]].find(branch["phrase"]) >= 0


def test_unverified_missing_quote_is_not_rendered_as_source_evidence(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        return {
            "project_title": "Bakery site",
            "summary": "Candidate summary.",
            "confirmed": [],
            "ambiguous": [],
            "missing": [{
                "text": "Payment provider",
                "source_quote": "The client has chosen Stripe.",
                "explanation": "Payment provider was not specified.",
                "status": "missing",
            }],
            "conflicts": [],
            "questions": [],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message("Build a bakery website with online ordering."))
    missing = result["missing"][0]
    assert missing["text"] == "Payment provider"
    assert missing["source_quote"] == ""
    assert missing["source_start"] is None
    assert missing["source_end"] is None


def test_source_span_rejects_partial_words_and_finds_a_later_complete_match():
    from backend.app.services.rules import find_source_span

    source = "requests should be reviewed; request received"
    span = find_source_span(source, "request")
    assert span is not None
    assert source[span[0]:span[1]] == "request"
    assert span[0] == source.rfind("request")
    assert find_source_span("requests", "request") is None


def test_rule_context_quote_extends_to_complete_word_boundaries():
    leading_word = "p" * 80
    trailing_word = "s" * 110
    message = leading_word + " Customers may order online " + trailing_word

    branch = map_website_impacts(message, [])[0]

    assert branch["source_quote"].startswith(leading_word)
    assert branch["source_quote"].endswith(trailing_word)
    assert message[branch["source_start"]:branch["source_end"]] == branch["source_quote"]


def test_ai_partial_word_quote_is_not_accepted_as_confirmed(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        return {
            "project_title": "Bakery site",
            "summary": "Candidate summary.",
            "confirmed": [{
                "text": "request",
                "source_quote": "request",
                "explanation": "Candidate fact.",
                "status": "confirmed",
            }],
            "ambiguous": [],
            "missing": [],
            "conflicts": [],
            "questions": [],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message("The customer requests a bakery website."))

    assert result["confirmed"] == []
    assert any(item["text"] == "request" and item["source_quote"] == "" for item in result["missing"])


def test_ai_questions_already_covered_by_order_branch_are_removed(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        return {
            "project_title": "Bakery site",
            "summary": "Candidate summary.",
            "confirmed": [],
            "ambiguous": [{
                "phrase": "order online",
                "source_quote": "customers to order online",
                "why_it_matters": "The ordering model changes the scope.",
                "interpretations": [
                    {"label": "A", "meaning": "Enquiry only"},
                    {"label": "B", "meaning": "Manual order request"},
                ],
            }],
            "missing": [],
            "conflicts": [],
            "questions": [
                {"prompt": "What do you mean by order online?", "rationale": "Choose a workflow.", "options": [], "impact": "high"},
                {"prompt": "Should customers pay online when placing orders?", "rationale": "Payment changes ordering scope.", "options": [], "impact": "high"},
                {"prompt": "Should customers use a cart and checkout?", "rationale": "Checkout changes deliverables.", "options": [], "impact": "high"},
                {"prompt": "What is the preferred method for order confirmation?", "rationale": "Clarifying the order process changes the workflow.", "options": [], "impact": "high"},
                {"prompt": "Which brand colours should the website use?", "rationale": "Visual direction needs clarification.", "options": [], "impact": "low"},
            ],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message(
        "The bakery wants customers to order online and needs a website."
    ))

    prompts = [question["prompt"] for question in result["questions"]]
    assert prompts.count("What do you mean by “order online”?") == 1
    assert any("brand colours" in prompt.casefold() for prompt in prompts)
    assert not any("pay online" in prompt.casefold() for prompt in prompts)
    assert not any("cart and checkout" in prompt.casefold() for prompt in prompts)
    assert not any("preferred method for order confirmation" in prompt.casefold() for prompt in prompts)



def test_ai_ambiguity_about_manual_order_vs_checkout_is_covered_by_order_branch():
    message = (
        "Customers should be able to order online, but we have not decided whether "
        "this means sending an order request for manual confirmation or paying through checkout."
    )
    ai_candidate = {
        "phrase": "we have not decided whether this means sending an order request for manual confirmation or paying through checkout",
        "source_quote": "we have not decided whether this means sending an order request for manual confirmation or paying through checkout",
        "why_it_matters": "The ordering workflow is unclear.",
        "interpretations": [
            {"label": "A", "meaning": "Manual order request"},
            {"label": "B", "meaning": "Online checkout"},
        ],
    }

    result = map_website_impacts(message, [ai_candidate])

    assert len(result) == 1
    assert result[0]["mapping_source"] == "deterministic_website_rule"
    assert result[0]["phrase"] == "order online"


def test_unrelated_ai_ambiguity_is_preserved_when_order_branch_is_present():
    message = "Customers should order online. The design should feel modern."
    ai_candidate = {
        "phrase": "modern",
        "source_quote": "modern",
        "why_it_matters": "Visual direction is subjective.",
        "interpretations": [
            {"label": "A", "meaning": "Minimal"},
            {"label": "B", "meaning": "Decorative"},
        ],
    }

    result = map_website_impacts(message, [ai_candidate])

    assert any(item["mapping_source"] == "deterministic_website_rule" for item in result)
    assert any(item["phrase"] == "modern" and item["mapping_source"] == "ai_candidate" for item in result)



def test_relative_event_deadline_requires_a_specific_calendar_date():
    from backend.app.services.rules import needs_calendar_deadline_clarification

    assert needs_calendar_deadline_clarification(
        "We hope to launch before our summer promotion."
    )
    assert not needs_calendar_deadline_clarification(
        "We need the website ready by 2026-12-13."
    )
    assert not needs_calendar_deadline_clarification(
        "Please build a bakery website with a product catalogue."
    )


def test_ai_analysis_adds_missing_calendar_deadline_and_question(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        return {
            "project_title": "Bakery site",
            "summary": "Candidate summary.",
            "confirmed": [],
            "ambiguous": [],
            "missing": [],
            "conflicts": [],
            "questions": [],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message(
        "We need a bakery website and hope to launch before our summer promotion."
    ))

    assert any(item["text"] == "Specific calendar launch date" for item in result["missing"])
    assert any(
        question["prompt"] == "What calendar date should the website be ready for?"
        for question in result["questions"]
    )


def test_manual_fallback_adds_deadline_question_even_with_an_order_branch():
    result = manual_fallback_analysis(
        "Build a bakery website and let customers order online before our summer promotion."
    )

    assert any(item["text"] == "Specific calendar launch date" for item in result["missing"])
    assert any("calendar date" in question["prompt"].casefold() for question in result["questions"])



def test_date_question_is_not_removed_by_order_branch_overlap_terms():
    from backend.app.services.rules import is_covered_by_branch_rule_question

    order_branch = map_website_impacts(
        "Customers should be able to order online.", []
    )
    date_question = {
        "prompt": "What calendar date should the website be ready for?",
        "rationale": (
            "A specific calendar date is needed for delivery planning."
        ),
        "options": [],
        "impact": "high",
    }

    assert not is_covered_by_branch_rule_question(date_question, order_branch)


def test_order_evidence_quote_includes_complete_ambiguity_sentence():
    message = (
        "Hi, customers should order online, but we have not decided whether "
        "this means sending an order request for manual confirmation or paying "
        "through checkout. Please include a contact form."
    )
    branch = map_website_impacts(message, [])[0]

    assert branch["source_quote"] == (
        "Hi, customers should order online, but we have not decided whether "
        "this means sending an order request for manual confirmation or paying "
        "through checkout."
    )
    assert message[branch["source_start"]:branch["source_end"]] == branch["source_quote"]



def test_order_evidence_quote_starts_at_sentence_containing_decision_phrase():
    message = (
        "Hi, I run a small bakery. We need a website to display cakes. "
        "Customers should order online, but checkout versus manual confirmation is undecided. "
        "Please include a contact form."
    )
    branch = map_website_impacts(message, [])[0]

    assert branch["source_quote"] == (
        "Customers should order online, but checkout versus manual confirmation is undecided."
    )
    assert message[branch["source_start"]:branch["source_end"]] == branch["source_quote"]



def test_relative_deadline_rephrasing_question_is_suppressed_but_event_date_question_remains(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        message = (
            "We need a bakery website and hope to launch before our summer promotion."
        )
        return {
            "project_title": "Bakery site",
            "summary": "Candidate summary.",
            "confirmed": [],
            "ambiguous": [{
                "phrase": "before our summer promotion",
                "source_quote": "before our summer promotion",
                "why_it_matters": "The launch timing is not precise.",
                "interpretations": [
                    {"label": "A", "meaning": "A specific launch date"},
                    {"label": "B", "meaning": "Any time before the promotion"},
                ],
            }],
            "missing": [],
            "conflicts": [],
            "questions": [
                {
                    "prompt": "What is the exact date for the summer promotion?",
                    "rationale": "The event date provides a planning reference.",
                    "options": [],
                    "impact": "high",
                },
                {
                    "prompt": "What do you mean by 'before our summer promotion'?",
                    "rationale": "The timing phrase could have multiple meanings.",
                    "options": ["Specific date", "Flexible timing"],
                    "impact": "high",
                },
            ],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message(
        "We need a bakery website and hope to launch before our summer promotion."
    ))

    prompts = [question["prompt"].casefold() for question in result["questions"]]
    assert "what calendar date should the website be ready for?" in prompts
    assert "what is the exact date for the summer promotion?" in prompts
    assert not any("what do you mean by" in prompt and "promotion" in prompt for prompt in prompts)



def test_undated_relative_deadline_is_missing_not_speculative_ai_ambiguity(monkeypatch):
    async def fake_complete_json(system_prompt, user_prompt):
        return {
            "project_title": "Bakery site",
            "summary": "Candidate summary.",
            "confirmed": [],
            "ambiguous": [
                {
                    "phrase": "before our summer promotion",
                    "source_quote": "before our summer promotion",
                    "why_it_matters": "The timing phrase is relative.",
                    "interpretations": [
                        {"label": "A", "meaning": "Promotion in June"},
                        {"label": "B", "meaning": "Promotion later in summer"},
                    ],
                },
                {
                    "phrase": "modern",
                    "source_quote": "modern",
                    "why_it_matters": "The visual direction is subjective.",
                    "interpretations": [
                        {"label": "A", "meaning": "Minimal"},
                        {"label": "B", "meaning": "Decorative"},
                    ],
                },
            ],
            "missing": [],
            "conflicts": [],
            "questions": [
                {
                    "prompt": "What do you mean by before our summer promotion?",
                    "rationale": "The timing phrase is relative.",
                    "options": ["Promotion in June", "Promotion later in summer"],
                    "impact": "high",
                },
                {
                    "prompt": "What calendar date should the website be ready for?",
                    "rationale": "A date is needed.",
                    "options": [],
                    "impact": "high",
                },
                {
                    "prompt": "What do you mean by modern?",
                    "rationale": "Visual direction is subjective.",
                    "options": ["Minimal", "Decorative"],
                    "impact": "medium",
                },
            ],
        }

    monkeypatch.setattr(analyzer, "complete_json", fake_complete_json)
    result = asyncio.run(analyzer.analyse_message(
        "The design should feel modern. We hope to launch before our summer promotion."
    ))

    phrases = [item["phrase"].casefold() for item in result["ambiguous"]]
    assert "before our summer promotion" not in phrases
    assert "modern" in phrases
    assert any(item["text"] == "Specific calendar launch date" for item in result["missing"])
    prompts = [question["prompt"].casefold() for question in result["questions"]]
    assert "what calendar date should the website be ready for?" in prompts
    assert any("what do you mean by" in prompt and "modern" in prompt for prompt in prompts)
    assert not any("what do you mean by" in prompt and "promotion" in prompt for prompt in prompts)
    assert not any("promotion in june" in str(item).casefold() for item in result["ambiguous"])
