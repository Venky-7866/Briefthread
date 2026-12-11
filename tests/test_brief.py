from backend.app.services.brief import compile_brief

def test_brief_keeps_unapproved_answer_open():
    project = {
        "title":"Bakery site",
        "original_message":"Build a bakery website.",
        "analysis":{"summary":"A bakery website.","confirmed":[],"ambiguous":[]},
    }
    questions=[{"id":"q1","prompt":"Should users pay online?","impact":"high"}]
    brief=compile_brief(project,questions,[])
    assert "awaiting client response and freelancer approval" in brief
    assert "Should users pay online?" in brief

def test_brief_includes_only_approved_decisions():
    project = {
        "title":"Bakery site",
        "original_message":"Build a bakery website.",
        "analysis":{"summary":"A bakery website.","confirmed":[],"ambiguous":[]},
    }
    questions=[{"id":"q1","prompt":"Order flow?","impact":"high"}]
    decisions=[{"question_id":"q1","approved_answer":"Manual confirmation"}]
    brief=compile_brief(project,questions,decisions)
    assert "Manual confirmation" in brief
    assert "awaiting client response" not in brief
