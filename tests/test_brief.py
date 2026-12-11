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
