from backend.app.services.rules import map_website_impacts

def test_order_online_maps_three_distinct_scopes():
    result = map_website_impacts("Build a bakery website and let customers order online.", [])
    assert len(result) == 1
    assert len(result[0]["interpretations"]) == 3
    assert result[0]["interpretations"][0]["effort"] == "low"
    assert result[0]["interpretations"][2]["effort"] == "high"

def test_unmatched_ai_ambiguity_is_preserved():
    item = {"phrase":"modern design","source_quote":"modern design","why_it_matters":"Subjective","interpretations":[]}
    result = map_website_impacts("We need a modern design.", [item])
    assert any(x["phrase"] == "modern design" for x in result)
