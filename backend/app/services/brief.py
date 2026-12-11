def _selected_interpretations(analysis: dict, questions: list[dict], approved_by_question: dict) -> dict:
    selected = {}
    for question in questions:
        answer = approved_by_question.get(question["id"])
        if not answer:
            continue
        prompt = question.get("prompt", "").casefold()
        for ambiguity in analysis.get("ambiguous", []):
            phrase = ambiguity.get("phrase", "")
            expected = f"What do you mean by “{phrase}”?".casefold()
            if prompt != expected:
                continue
            match = next(
                (
                    option for option in ambiguity.get("interpretations", [])
                    if answer.casefold().startswith(option.get("label", "").casefold())
                ),
                None,
            )
            if match:
                selected[phrase] = {"option": match, "answer": answer}
            break
    return selected


def compile_brief(project: dict, questions: list[dict], decisions: list[dict]) -> str:
    approved_by_question = {item["question_id"]: item["approved_answer"] for item in decisions}
    analysis = project["analysis"]
    selected = _selected_interpretations(analysis, questions, approved_by_question)
    lines = [
        f"# Project brief: {project['title']}",
        "",
        "## Project objective",
        analysis.get("summary", "Objective to be confirmed."),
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
        lines.append("- No requirements have been confirmed from the original message yet.")

    lines.extend(["", "## Approved client decisions"])
    approved_count = 0
    for question in questions:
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
            lines.append(f"- Approved interpretation for “{phrase}”: **{option['label']}** — {option['meaning']}")
            lines.extend(f"  - [ ] {deliverable}" for deliverable in option.get("deliverables", []))
    else:
        lines.append("- To be confirmed. Candidate interpretation deliverables are not part of the approved scope.")

    lines.extend(["", "## Dependencies"])
    dependency_lines = []
    for phrase, item in selected.items():
        for dependency in item["option"].get("dependencies", []):
            dependency_lines.append(f"- {dependency} _(for approved {item['option']['label']} branch; confirm details before estimating)_")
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
        lines.append("- No interpretation has been explicitly excluded yet; confirm exclusions with the client.")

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
        "- Completion and review criteria for each deliverable: To be confirmed with the client before work is treated as agreed scope.",
        "",
        "## Open questions / awaiting confirmation",
    ])
    open_items = [q for q in questions if q["id"] not in approved_by_question]
    if open_items:
        lines.extend(
            f"- {q['prompt']} _(Impact: {q['impact']}; awaiting client response and freelancer approval.)_"
            for q in open_items
        )
    else:
        lines.append("- None.")

    lines.extend(["", "## Remaining interpretation choices"])
    for ambiguity in analysis.get("ambiguous", []):
        phrase = ambiguity.get("phrase", "")
        selected_option = selected.get(phrase, {}).get("option")
        if selected_option:
            lines.append(f"- “{phrase}” — approved branch: {selected_option['label']}.")
        else:
            lines.append(f"- “{phrase}” — no branch has been approved; options remain candidates only.")
            for option in ambiguity.get("interpretations", []):
                lines.append(
                    f"  - {option['label']}: {option['meaning']} "
                    f"Deliverables: {', '.join(option.get('deliverables', [])) or 'To be confirmed'}."
                )

    lines.extend([
        "",
        "## Approval status",
        f"- {approved_count} client decision(s) approved by the freelancer.",
        f"- {len(open_items)} question(s) still awaiting confirmation.",
        "",
        "---",
        "Generated by BriefThread. This is an editable draft, not a contract or an automatic scope commitment. Review it before sharing or relying on it.",
    ])
    return "\n".join(lines)
