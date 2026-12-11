from backend.app.services.brief import compile_brief


def test_brief_keeps_unapproved_answer_open():
    project = {
        "title": "Bakery site",
        "original_message": "Build a bakery website.",
        "analysis": {"summary": "A bakery website.", "confirmed": [], "ambiguous": []},
    }
    questions = [{"id": "q1", "prompt": "Should users pay online?", "impact": "high"}]
    brief = compile_brief(project, questions, [])
    assert "awaiting client response and freelancer approval" in brief
    assert "Should users pay online?" in brief


def test_brief_includes_only_approved_decisions():
    project = {
        "title": "Bakery site",
        "original_message": "Build a bakery website.",
        "analysis": {"summary": "A bakery website.", "confirmed": [], "ambiguous": []},
    }
    questions = [{"id": "q1", "prompt": "Order flow?", "impact": "high"}]
    decisions = [{"question_id": "q1", "approved_answer": "Manual confirmation"}]
    brief = compile_brief(project, questions, decisions)
    assert "Manual confirmation" in brief
    assert "awaiting client response" not in brief


def test_brief_only_marks_the_approved_interpretation_as_scope():
    project = {
        "title": "Bakery website",
        "original_message": "Customers should order online.",
        "analysis": {
            "summary": "A bakery website request.",
            "confirmed": [{"text": "Customers should order online.", "source_quote": "Customers should order online."}],
            "ambiguous": [{
                "phrase": "order online",
                "source_quote": "Customers should order online.",
                "why_it_matters": "The order flow changes the scope.",
                "interpretations": [
                    {"label": "A — Enquiry only", "meaning": "Enquiry form.", "deliverables": ["Enquiry form"], "dependencies": ["Recipient"]},
                    {"label": "B — Manual order request", "meaning": "Manual confirmation.", "deliverables": ["Order form"], "dependencies": ["Pickup or delivery"]},
                    {"label": "C — Full online checkout", "meaning": "Checkout and payment.", "deliverables": ["Cart", "Payment integration"], "dependencies": ["Payment provider"]},
                ],
            }],
        },
    }
    questions = [
        {"id": "branch", "prompt": "What do you mean by “order online”?", "impact": "high"},
        {"id": "pickup", "prompt": "Will customers collect or receive delivery?", "impact": "high"},
    ]
    decisions = [{"question_id": "branch", "approved_answer": "B — Manual order request: Manual confirmation."}]
    brief = compile_brief(project, questions, decisions)
    assert "Approved interpretation for “order online”: **B — Manual order request**" in brief
    assert "- [ ] Order form" in brief
    assert "C — Full online checkout" in brief
    assert "Payment integration" not in brief.split("## Deliverables checklist", 1)[1].split("## Dependencies", 1)[0]
    assert "Will customers collect or receive delivery?" in brief
    assert "## Responsibilities" in brief
    assert "## Milestones and timeline" in brief
    assert "## Acceptance criteria" in brief


def test_brief_does_not_promote_unapproved_model_summary_to_project_objective():
    project = {
        "title": "Bakery site",
        "original_message": "Build a bakery website.",
        "analysis": {
            "summary": "The client wants a global marketplace with subscriptions.",
            "confirmed": [],
            "ambiguous": [],
        },
    }
    brief = compile_brief(project, [], [])
    objective = brief.split("## Project objective", 1)[1].split("## Original client request", 1)[0]
    assert "global marketplace" not in objective
    assert "To be confirmed" in objective


def test_brief_includes_acceptance_criteria_from_the_approved_branch_only():
    project = {
        "title": "Bakery site",
        "original_message": "Customers should order online.",
        "analysis": {
            "summary": "A bakery website.",
            "confirmed": [],
            "ambiguous": [{
                "phrase": "order online",
                "source_quote": "Customers should order online.",
                "why_it_matters": "The order flow changes the scope.",
                "interpretations": [
                    {
                        "label": "A — Enquiry only",
                        "meaning": "Enquiry form.",
                        "deliverables": ["Enquiry form"],
                        "dependencies": ["Recipient"],
                        "acceptance_criteria": ["The enquiry recipient receives the form submission."],
                    },
                    {
                        "label": "B — Manual order request",
                        "meaning": "Manual confirmation.",
                        "deliverables": ["Order form"],
                        "dependencies": ["Pickup or delivery"],
                        "acceptance_criteria": ["The bakery can manually confirm or decline requests."],
                    },
                    {
                        "label": "C — Full online checkout",
                        "meaning": "Checkout and payment.",
                        "deliverables": ["Cart", "Payment integration"],
                        "dependencies": ["Payment provider"],
                        "acceptance_criteria": ["Failed payments produce a clear outcome."],
                    },
                ],
            }],
        },
    }
    questions = [{"id": "branch", "prompt": "What do you mean by “order online”?", "impact": "high"}]
    decisions = [{"question_id": "branch", "approved_answer": "B — Manual order request: Manual confirmation."}]
    brief = compile_brief(project, questions, decisions)
    criteria = brief.split("## Acceptance criteria", 1)[1].split("## Open questions", 1)[0]
    assert "The bakery can manually confirm or decline requests." in criteria
    assert "Failed payments" not in criteria


def test_edited_branch_question_keeps_its_selected_scope_link():
    project = {
        "title": "Bakery site",
        "original_message": "Customers should order online.",
        "analysis": {
            "summary": "Candidate summary.",
            "confirmed": [],
            "ambiguous": [{
                "phrase": "order online",
                "source_quote": "Customers should order online.",
                "why_it_matters": "The order flow changes the scope.",
                "interpretations": [{
                    "label": "B — Manual order request",
                    "meaning": "Manual order confirmation.",
                    "deliverables": ["Order request form"],
                    "dependencies": ["Bakery confirmation owner"],
                    "acceptance_criteria": ["The bakery can confirm each request."],
                }],
            }],
        },
    }
    questions = [{
        "id": "q1",
        "prompt": "Which order workflow should the bakery use?",
        "branch_phrase": "order online",
        "active": 1,
        "impact": "high",
    }]
    decisions = [{
        "question_id": "q1",
        "approved_answer": "B — Manual order request: Manual confirmation.",
    }]
    brief = compile_brief(project, questions, decisions)
    assert "Approved interpretation for “order online”" in brief
    assert "Order request form" in brief
    assert "The bakery can confirm each request." in brief
