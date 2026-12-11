"""Deterministic website-project impact and question-priority rules.

The LLM proposes language candidates. These rules determine known website branches,
their deliverable impacts, and the follow-up questions activated after approval.
"""

import re


def _is_word_character(value: str) -> bool:
    return value.isalnum() or value == "_"


def find_source_span(source: str, candidate: str) -> tuple[int, int] | None:
    """Find an exact source substring without accepting a partial word at either edge."""
    if not source or not candidate:
        return None

    search_from = 0
    while True:
        start = source.find(candidate, search_from)
        if start < 0:
            return None
        end = start + len(candidate)
        splits_left_word = (
            start > 0
            and _is_word_character(source[start - 1])
            and _is_word_character(candidate[0])
        )
        splits_right_word = (
            end < len(source)
            and _is_word_character(candidate[-1])
            and _is_word_character(source[end])
        )
        if not splits_left_word and not splits_right_word:
            return start, end
        search_from = start + 1

WEBSITE_DECISION_RULES = [
    {
        "keywords": ["order online", "online order", "place an order", "ordering"],
        "phrase": "order online",
        "question_overlap_terms": [
            "order online", "online order", "ordering", "order request", "orders", "checkout",
            "order confirmation", "confirmation method", "preferred method", "order process",
            "ordering method", "ordering process", "shopping cart", "cart", "payment", "pay",
            "enquiry", "pickup", "delivery", "availability", "inventory", "stock",
            "fulfilment", "fulfillment", "manual confirmation",
        ],
        "options": [
            {
                "label": "A — Enquiry only",
                "meaning": "Visitors submit an enquiry or contact form; no order is created.",
                "deliverables": ["Contact or enquiry form", "Email notification"],
                "dependencies": ["Form fields", "Notification recipient"],
                "effort": "low",
                "acceptance_criteria": [
                    "Product catalogue is visible without creating an order.",
                    "The enquiry form validates required fields and confirms successful submission.",
                    "The configured enquiry recipient receives the submitted request.",
                    "No cart, checkout or payment is presented as part of this branch.",
                ],
                "follow_up_questions": [
                    {"prompt": "Who should receive each customer enquiry?", "rationale": "The notification recipient determines how enquiries reach the bakery.", "options": [], "impact": "medium"},
                    {"prompt": "Which details must the enquiry form collect?", "rationale": "The required fields define the form and the information the bakery needs to respond.", "options": ["Customer name and contact details", "Product or item of interest", "Message only", "Other / not decided"], "impact": "medium"},
                ],
            },
            {
                "label": "B — Manual order request",
                "meaning": "Visitors submit an order request and the business confirms it manually.",
                "deliverables": ["Product catalogue", "Order request form", "Order confirmation workflow"],
                "dependencies": ["Product data", "Availability process", "Manual confirmation owner"],
                "effort": "medium",
                "acceptance_criteria": [
                    "Customers can select products and submit an order request.",
                    "The request is stored or delivered to the named bakery order owner.",
                    "The bakery can manually confirm or decline the request.",
                    "No online payment or automatic stock deduction is assumed.",
                ],
                "follow_up_questions": [
                    {"prompt": "Will customers collect orders, receive delivery, or have both options?", "rationale": "Pickup and delivery change the order fields and fulfilment workflow.", "options": ["Pickup", "Delivery", "Both", "Not decided"], "impact": "high"},
                    {"prompt": "Who will review and manually confirm each order request?", "rationale": "The order request needs a clear person or team responsible for confirmation.", "options": [], "impact": "medium"},
                    {"prompt": "Which product and availability details should customers see before submitting an order request?", "rationale": "These details define the catalogue content and availability rules.", "options": [], "impact": "medium"},
                ],
            },
            {
                "label": "C — Full online checkout",
                "meaning": "Visitors use a cart and checkout flow, potentially including online payment and order management.",
                "deliverables": ["Product catalogue", "Shopping cart", "Checkout", "Payment integration", "Order management"],
                "dependencies": ["Payment provider", "Shipping or fulfilment rules", "Tax and refund policy", "Product inventory"],
                "effort": "high",
                "acceptance_criteria": [
                    "Customers can review a cart and complete checkout.",
                    "Successful and failed payment outcomes are handled explicitly.",
                    "Each order receives a traceable status.",
                    "Refund, fulfilment and stock rules are reflected in order handling.",
                ],
                "follow_up_questions": [
                    {"prompt": "Which payment provider should handle online checkout?", "rationale": "The payment provider determines the payment integration and test requirements.", "options": [], "impact": "high"},
                    {"prompt": "Will orders be picked up, delivered, or have both fulfilment options?", "rationale": "Fulfilment rules affect checkout fields, delivery charges and order handling.", "options": ["Pickup", "Delivery", "Both", "Not decided"], "impact": "high"},
                    {"prompt": "How should product stock and availability be managed?", "rationale": "Inventory handling affects product data and whether orders can be accepted.", "options": ["Updated manually by the bakery", "Connected inventory system", "No stock tracking", "Not decided"], "impact": "medium"},
                    {"prompt": "Which order-status, failed-payment and refund rules must the checkout support?", "rationale": "These rules define important payment and order-management behaviour.", "options": [], "impact": "high"},
                ],
            },
        ],
    },
    {
        "keywords": ["login", "sign in", "user account", "register", "account"],
        "phrase": "user accounts",
        "question_overlap_terms": [
            "login", "sign in", "user account", "accounts", "register", "registration",
            "password reset", "dashboard", "authentication", "permissions",
        ],
        "options": [
            {"label": "A — No accounts", "meaning": "Visitors use the site without registering.", "deliverables": ["Public pages"], "dependencies": [], "effort": "low"},
            {"label": "B — Basic accounts", "meaning": "Users can register and sign in.", "deliverables": ["Registration", "Login", "Password reset"], "dependencies": ["Authentication method", "User data fields"], "effort": "medium"},
            {"label": "C — Accounts with dashboard", "meaning": "Users sign in and manage profile or activity in a dashboard.", "deliverables": ["Authentication", "User dashboard", "Profile management"], "dependencies": ["Dashboard data", "Permissions", "Account lifecycle"], "effort": "high"},
        ],
    },
    {
        "keywords": ["booking", "book online", "appointment", "schedule"],
        "phrase": "online booking",
        "question_overlap_terms": [
            "booking", "book online", "appointment", "schedule", "availability", "time slot",
            "payment", "cancellation", "refund", "calendar",
        ],
        "options": [
            {"label": "A — Booking enquiry", "meaning": "A form sends a booking request for manual follow-up.", "deliverables": ["Booking enquiry form", "Email notification"], "dependencies": ["Required booking details", "Manual confirmation process"], "effort": "low"},
            {"label": "B — Availability-based booking", "meaning": "Users select from available time slots.", "deliverables": ["Availability calendar", "Slot selection", "Booking confirmation"], "dependencies": ["Working hours", "Capacity rules", "Calendar source"], "effort": "medium"},
            {"label": "C — Booking with payment", "meaning": "Users book a slot and pay online.", "deliverables": ["Availability calendar", "Booking workflow", "Payment integration"], "dependencies": ["Payment provider", "Cancellation policy", "Refund rules"], "effort": "high"},
        ],
    },
]

MONTH_NAMES = (
    "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    "jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
)
CALENDAR_DATE_PATTERN = re.compile(
    rf"\b(?:"
    rf"20\d{{2}}[-/]\d{{1,2}}[-/]\d{{1,2}}"
    rf"|\d{{1,2}}[-/]\d{{1,2}}[-/]20\d{{2}}"
    rf"|(?:{MONTH_NAMES})\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+20\d{{2}})?"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTH_NAMES})(?:,?\s+20\d{{2}})?"
    rf")\b",
    flags=re.IGNORECASE,
)
RELATIVE_DEADLINE_PATTERN = re.compile(
    r"\b(?:asap|soon|quickly|urgent|before|by|until|no later than|deadline|"
    r"launch|go live|ready|promotion|event|due)\b",
    flags=re.IGNORECASE,
)


def needs_calendar_deadline_clarification(message: str) -> bool:
    """Detect relative/event-based timing that has no explicit calendar date."""
    return bool(RELATIVE_DEADLINE_PATTERN.search(message)) and not bool(
        CALENDAR_DATE_PATTERN.search(message)
    )


HIGH_PRIORITY_TERMS = (
    "order", "payment", "checkout", "booking", "delivery", "shipping",
    "fulfilment", "fulfillment", "inventory", "stock", "deadline", "launch",
    "login", "authentication", "integration", "refund", "tax", "availability",
    "schedule", "confirmation", "account", "deadline", "timeline", "calendar date",
    "launch date", "ready by", "when should", "quickly", "urgent", "soon",
)
MEDIUM_PRIORITY_TERMS = (
    "product", "catalogue", "catalog", "form", "notification", "contact",
    "content", "customer", "field", "page", "responsible", "recipient",
)


def is_covered_by_branch_rule_question(question: dict, ambiguities: list[dict]) -> bool:
    """Return true when a candidate question is already owned by a deterministic branch."""
    question_text = str(question.get("prompt", "")).casefold()

    for ambiguity in ambiguities:
        if ambiguity.get("mapping_source") != "deterministic_website_rule":
            continue
        phrase = str(ambiguity.get("phrase", "")).casefold()
        for rule in WEBSITE_DECISION_RULES:
            aliases = [rule["phrase"], *rule["keywords"]]
            if not any(
                phrase == alias.casefold()
                or phrase in alias.casefold()
                or alias.casefold() in phrase
                for alias in aliases
            ):
                continue
            for term in rule.get("question_overlap_terms", []):
                if re.search(rf"(?<!\w){re.escape(term.casefold())}(?!\w)", question_text):
                    return True
    return False


def question_priority(question: dict) -> str:
    """Rank questions using explicit website scope/dependency rules, not LLM confidence."""
    text = " ".join(str(question.get(key, "")) for key in ("prompt", "rationale", "impact")).casefold()
    if any(term in text for term in HIGH_PRIORITY_TERMS):
        return "high"
    if any(term in text for term in MEDIUM_PRIORITY_TERMS):
        return "medium"
    return "low"

def _rule_for_deterministic_ambiguity(ambiguity: dict) -> dict | None:
    phrase = str(ambiguity.get("phrase", "")).casefold().strip()
    if ambiguity.get("mapping_source") != "deterministic_website_rule":
        return None
    for rule in WEBSITE_DECISION_RULES:
        aliases = [rule["phrase"], *rule["keywords"]]
        if any(
            phrase == alias.casefold()
            or phrase in alias.casefold()
            or alias.casefold() in phrase
            for alias in aliases
        ):
            return rule
    return None


def _ai_ambiguity_overlaps_deterministic_branch(candidate: dict, mapped: list[dict]) -> bool:
    """Suppress a second AI ambiguity when its wording is already resolved by a rule branch."""
    candidate_phrase = str(candidate.get("phrase", "")).casefold()
    for existing in mapped:
        rule = _rule_for_deterministic_ambiguity(existing)
        if not rule:
            continue
        for term in rule.get("question_overlap_terms", []):
            if re.search(rf"(?<!\w){re.escape(term.casefold())}(?!\w)", candidate_phrase):
                return True
    return False


def map_website_impacts(message: str, ai_ambiguities: list[dict]) -> list[dict]:
    mapped = []
    for rule in WEBSITE_DECISION_RULES:
        matches = []
        for keyword in rule["keywords"]:
            pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
            match = re.search(pattern, message, flags=re.IGNORECASE)
            if match:
                matches.append((match.start(), match.end(), keyword))
        if not matches:
            continue

        start, end, matched_keyword = min(matches, key=lambda item: item[0])
        exact_phrase = message[start:end]
        sentence_start = max(
            message.rfind(".", 0, start),
            message.rfind("!", 0, start),
            message.rfind("?", 0, start),
        ) + 1
        while sentence_start < len(message) and message[sentence_start].isspace():
            sentence_start += 1
        sentence_ends = [
            position + 1
            for punctuation in (".", "!", "?")
            if (position := message.find(punctuation, end)) >= 0
        ]
        sentence_end = min(sentence_ends) if sentence_ends else len(message)

        if sentence_end - sentence_start <= 2000:
            context_start, context_end = sentence_start, sentence_end
        else:
            context_start = max(0, start - 70)
            context_end = min(len(message), end + 90)

        # A context window may land inside a long word. Extend it rather than
        # displaying a misleading truncated fragment as source evidence.
        while (
            context_start > 0
            and _is_word_character(message[context_start - 1])
            and _is_word_character(message[context_start])
        ):
            context_start -= 1
        while (
            context_end < len(message)
            and _is_word_character(message[context_end - 1])
            and _is_word_character(message[context_end])
        ):
            context_end += 1
        raw_quote = message[context_start:context_end]
        leading_space = len(raw_quote) - len(raw_quote.lstrip())
        source_quote = raw_quote.strip()
        source_start = context_start + leading_space
        mapped.append({
            "phrase": exact_phrase,
            "source_quote": source_quote,
            "source_start": source_start,
            "source_end": source_start + len(source_quote),
            "why_it_matters": "Different interpretations change the deliverables, dependencies and implementation effort.",
            "interpretations": rule["options"],
            "mapping_source": "deterministic_website_rule",
        })

    known = {item["phrase"].casefold() for item in mapped}
    for item in ai_ambiguities:
        candidate_phrase = item.get("phrase", "").casefold()
        if candidate_phrase in known:
            continue
        if _ai_ambiguity_overlaps_deterministic_branch(item, mapped):
            continue
        mapped.append({**item, "mapping_source": "ai_candidate"})
    return mapped

def get_branch_selection(phrase: str, selected_answer: str) -> dict | None:
    """Return the deterministic branch selected by an explicitly approved answer."""
    normalised_phrase = phrase.casefold().strip()
    for rule in WEBSITE_DECISION_RULES:
        matches_rule = (
            rule["phrase"].casefold() in normalised_phrase
            or normalised_phrase in rule["phrase"].casefold()
            or any(keyword.casefold() in normalised_phrase for keyword in rule["keywords"])
        )
        if not matches_rule:
            continue
        for option in rule["options"]:
            if selected_answer.strip().casefold().startswith(option["label"].casefold()):
                return option
    return None


def follow_up_questions_for_selection(phrase: str, selected_answer: str) -> list[dict]:
    """Return only the follow-up questions for a recognised, approved branch choice."""
    selection = get_branch_selection(phrase, selected_answer)
    return selection.get("follow_up_questions", []) if selection else []
