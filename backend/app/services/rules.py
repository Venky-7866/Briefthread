"""Deterministic website-project impact rules. AI does not decide these mappings."""

WEBSITE_DECISION_RULES = [
    {
        "keywords": ["order online", "online order", "place an order", "ordering"],
        "phrase": "order online",
        "options": [
            {
                "label": "A — Enquiry only",
                "meaning": "Visitors submit an enquiry or contact form; no order is created.",
                "deliverables": ["Contact or enquiry form", "Email notification"],
                "dependencies": ["Form fields", "Notification recipient"],
                "effort": "low",
            },
            {
                "label": "B — Manual order request",
                "meaning": "Visitors submit an order request and the business confirms it manually.",
                "deliverables": ["Product catalogue", "Order request form", "Order confirmation workflow"],
                "dependencies": ["Product data", "Availability process", "Manual confirmation owner"],
                "effort": "medium",
            },
            {
                "label": "C — Full online checkout",
                "meaning": "Visitors use a cart and checkout flow, potentially including online payment and order management.",
                "deliverables": ["Product catalogue", "Shopping cart", "Checkout", "Payment integration", "Order management"],
                "dependencies": ["Payment provider", "Shipping or fulfilment rules", "Tax and refund policy", "Product inventory"],
                "effort": "high",
            },
        ],
    },
    {
        "keywords": ["login", "sign in", "user account", "register", "account"],
        "phrase": "user accounts",
        "options": [
            {"label": "A — No accounts", "meaning": "Visitors use the site without registering.", "deliverables": ["Public pages"], "dependencies": [], "effort": "low"},
            {"label": "B — Basic accounts", "meaning": "Users can register and sign in.", "deliverables": ["Registration", "Login", "Password reset"], "dependencies": ["Authentication method", "User data fields"], "effort": "medium"},
            {"label": "C — Accounts with dashboard", "meaning": "Users sign in and manage profile or activity in a dashboard.", "deliverables": ["Authentication", "User dashboard", "Profile management"], "dependencies": ["Dashboard data", "Permissions", "Account lifecycle"], "effort": "high"},
        ],
    },
    {
        "keywords": ["booking", "book online", "appointment", "schedule"],
        "phrase": "online booking",
        "options": [
            {"label": "A — Booking enquiry", "meaning": "A form sends a booking request for manual follow-up.", "deliverables": ["Booking enquiry form", "Email notification"], "dependencies": ["Required booking details", "Manual confirmation process"], "effort": "low"},
            {"label": "B — Availability-based booking", "meaning": "Users select from available time slots.", "deliverables": ["Availability calendar", "Slot selection", "Booking confirmation"], "dependencies": ["Working hours", "Capacity rules", "Calendar source"], "effort": "medium"},
            {"label": "C — Booking with payment", "meaning": "Users book a slot and pay online.", "deliverables": ["Availability calendar", "Booking workflow", "Payment integration"], "dependencies": ["Payment provider", "Cancellation policy", "Refund rules"], "effort": "high"},
        ],
    },
]

def map_website_impacts(message: str, ai_ambiguities: list[dict]) -> list[dict]:
    lowered = message.lower()
    mapped = []
    for rule in WEBSITE_DECISION_RULES:
        if any(keyword in lowered for keyword in rule["keywords"]):
            phrase = next((keyword for keyword in rule["keywords"] if keyword in lowered), rule["phrase"])
            source = message[max(0, lowered.find(phrase)-70):min(len(message), lowered.find(phrase)+len(phrase)+90)].strip()
            mapped.append({
                "phrase": phrase,
                "source_quote": source,
                "why_it_matters": "Different interpretations change the deliverables, dependencies and implementation effort.",
                "interpretations": rule["options"],
                "mapping_source": "deterministic_website_rule",
            })
    # Preserve AI-detected ambiguities that do not match a deterministic template.
    known = {item["phrase"].lower() for item in mapped}
    for item in ai_ambiguities:
        if item.get("phrase", "").lower() not in known:
            mapped.append({**item, "mapping_source": "ai_candidate"})
    return mapped
