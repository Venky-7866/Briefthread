def _selected_interpretations(
    analysis: dict,
    questions: list[dict],
    approved_by_question: dict,
) -> dict:
    selected = {}
    for question in questions:
        answer = approved_by_question.get(question["id"])
        if not answer:
            continue
        prompt = question.get("prompt", "").casefold()
        for ambiguity in analysis.get("ambiguous", []):
            phrase = ambiguity.get("phrase", "")
            expected = f"What do you mean by “{phrase}”?".casefold()
            # Keep branch linkage stable when a freelancer edits the displayed prompt.
            branch_link_matches = question.get("branch_phrase", "").casefold() == phrase.casefold()
            if not branch_link_matches and prompt != expected:
                continue
            match = next(
                (
                    option
                    for option in ambiguity.get("interpretations", [])
                    if answer.casefold().startswith(option.get("label", "").casefold())
                ),
                None,
            )
            if match:
                selected[phrase] = {"option": match, "answer": answer}
            break
    return selected


def _approved_objective(analysis: dict) -> str:
    """Never promote the model's free-form summary into an approved project objective."""
    confirmed = analysis.get("confirmed", [])
    if not confirmed:
        return (
            "To be confirmed. The model-generated working summary is not treated "
            "as an approved requirement or project objective."
        )
    statements = [item["text"] for item in confirmed if item.get("text")]
    if not statements:
        return "To be confirmed from source-verified requirements and freelancer-approved decisions."
    return "Source-verified requirements: " + "; ".join(statements)


def compile_brief(
    project: dict,
    questions: list[dict],
    decisions: list[dict],
) -> str:
    approved_by_question = {
        item["question_id"]: item["approved_answer"]
        for item in decisions
    }
    active_questions = [
        question for question in questions
        if question.get("active", 1)
    ]
    analysis = project["analysis"]
    selected = _selected_interpretations(
        analysis,
        active_questions,
        approved_by_question,
    )
    lines = [
        f"# Project brief: {project['title']}",
        "",
        "## Project objective",
        _approved_objective(analysis),
        "",
        "## Original client request",
        f"> {project['original_message'].replace(chr(10), chr(10) + '> ')}",
        "",
        "## Confirmed requirements",
    ]

    confirmed = analysis.get("confirmed", [])
    if confirmed:
        lines.extend(
            f"- {item['text']} _(Source: “{item['source_quote']}”)_"
            for item in confirmed
        )
    else:
        lines.append("- No source-verified requirements have been confirmed yet.")

    lines.extend(["", "## Approved client decisions"])
    approved_count = 0
    for question in active_questions:
        answer = approved_by_question.get(question["id"])
        if answer:
            lines.append(f"- **{question['prompt']}** {answer}")
            approved_count += 1
    if not approved_count:
        lines.append("- No client answers have been approved by the freelancer yet.")

    lines.extend(["", "## Deliverables checklist"])
    if selected:
        for phrase, item in selected.items():
            option = item["option"]
            lines.append(
                f"- Approved interpretation for “{phrase}”: "
                f"**{option['label']}** — {option['meaning']}"
            )
            lines.extend(
                f"  - [ ] {deliverable}"
                for deliverable in option.get("deliverables", [])
            )
    else:
        lines.append(
            "- To be confirmed. Candidate interpretation deliverables are not part of the approved scope."
        )

    lines.extend(["", "## Dependencies"])
    dependency_lines = []
    for item in selected.values():
        option = item["option"]
        for dependency in option.get("dependencies", []):
            dependency_lines.append(
                f"- {dependency} _(for approved {option['label']} branch; confirm details before estimating)_"
            )
    if dependency_lines:
        lines.extend(dependency_lines)
    else:
        lines.append("- Dependencies remain to be confirmed after an interpretation is approved.")

    lines.extend(["", "## Exclusions and unselected interpretations"])
    unselected_lines = []
    for ambiguity in analysis.get("ambiguous", []):
        phrase = ambiguity.get("phrase", "")
        selected_option = selected.get(phrase, {}).get("option")
        if selected_option:
            others = [
                option for option in ambiguity.get("interpretations", [])
                if option.get("label") != selected_option.get("label")
            ]
            if others:
                unselected_lines.append(
                    f"- For “{phrase}”, not selected for the current scope: "
                    + "; ".join(option["label"] for option in others)
                )
    if unselected_lines:
        lines.extend(unselected_lines)
    else:
        lines.append(
            "- No alternative interpretation has been explicitly excluded; confirm exclusions with the client."
        )

    selected_criteria = [
        criterion
        for item in selected.values()
        for criterion in item["option"].get("acceptance_criteria", [])
    ]
    lines.extend([
        "",
        "## Responsibilities",
        "- Client responsibilities: To be confirmed.",
        "- Freelancer responsibilities: To be confirmed.",
        "",
        "## Milestones and timeline",
        "- Delivery date and review milestones: To be confirmed.",
        "- Descriptive wording such as “quickly” is not a calendar deadline.",
        "",
        "## Acceptance criteria",
        *([f"- [ ] {criterion}" for criterion in selected_criteria] or [
            "- Branch-specific acceptance criteria remain to be confirmed after an interpretation is approved."
        ]),
        "- Any additional completion, review and sign-off criteria must be confirmed with the client.",
        "",
        "## Open questions / awaiting confirmation",
    ])
    open_items = [
        question for question in active_questions
        if question["id"] not in approved_by_question
    ]
    if open_items:
        lines.extend(
            f"- {question['prompt']} _(Impact: {question['impact']}; awaiting client response and freelancer approval.)_"
            for question in open_items
        )
    else:
        lines.append("- None.")

    lines.extend(["", "## Remaining interpretation choices"])
    for ambiguity in analysis.get("ambiguous", []):
        phrase = ambiguity.get("phrase", "")
        selected_option = selected.get(phrase, {}).get("option")
        if selected_option:
            lines.append(
                f"- “{phrase}” — approved branch: {selected_option['label']}."
            )
        else:
            lines.append(
                f"- “{phrase}” — no branch has been approved; options remain candidates only."
            )
            for option in ambiguity.get("interpretations", []):
                lines.append(
                    f"  - {option['label']}: {option['meaning']} "
                    f"Deliverables: {', '.join(option.get('deliverables', [])) or 'To be confirmed'}."
                )

    lines.extend([
        "",
        "## Approval status",
        f"- {approved_count} current client decision(s) approved by the freelancer.",
        f"- {len(open_items)} active question(s) still awaiting confirmation.",
        "",
        "---",
        "Generated by BriefThread. This is an editable draft, not a contract or an automatic scope commitment. Review it before sharing or relying on it.",
    ])
    return "\n".join(lines)
