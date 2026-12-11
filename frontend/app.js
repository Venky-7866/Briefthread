const $ = (id) => document.getElementById(id);
let activeProject = null;
let briefDirty = false;

const esc = (value = "") => String(value).replace(/[&<>"']/g, ch => ({
  "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
}[ch]));

const ownerTokenForActiveProject = () => {
  if (!activeProject?.id) return null;
  return localStorage.getItem("briefthread_owner_" + activeProject.id);
};

const api = async (url, options = {}) => {
  const ownerToken = ownerTokenForActiveProject();
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(ownerToken ? {"X-Owner-Token": ownerToken} : {}),
      ...(options.headers || {}),
    },
    cache: "no-store",
  });
  const data = await response.json().catch(() => ({detail:"Unexpected server response."}));
  if (!response.ok) throw new Error(data.detail || "Something went wrong.");
  return data;
};

function showError(message) {
  $("errorBox").textContent = message;
  $("errorBox").classList.remove("hidden");
}
function showWorkspaceNotice(message, type = "info") {
  const notice = $("workspaceNotice");
  if (!notice) return;
  notice.textContent = message;
  notice.classList.remove("hidden", "is-error", "is-success");
  if (type === "error") notice.classList.add("is-error");
  if (type === "success") notice.classList.add("is-success");
}
function empty(label) {
  return '<div class="empty">' + esc(label) + '</div>';
}
function shareUrlFor(project) {
  const path = project.share_path || localStorage.getItem("briefthread_share_" + project.id);
  return path ? location.origin + path : project.share_url || "";
}
function revealShareLink(url) {
  $("shareUrlOutput").value = url;
  $("openShareUrl").href = url;
  $("shareLinkPanel").classList.remove("hidden");
}
function persistProject(project) {
  try {
    if (project.share_path) localStorage.setItem("briefthread_share_" + project.id, project.share_path);
  } catch (error) {
    console.warn("BriefThread could not persist the client link in browser storage.", error);
  }
}
function restoreSharePath(project) {
  const path = localStorage.getItem("briefthread_share_" + project.id);
  return {...project, share_path:path || project.share_path || null, share_url:path ? location.origin + path : project.share_url || ""};
}
function applyProjectUpdate(updated) {
  activeProject = restoreSharePath(updated);
  renderProject(activeProject);
}

function resizeClientMessage() {
  const field = $("clientMessage");
  field.style.height = "auto";
  const maxHeight = 420;
  const nextHeight = Math.min(field.scrollHeight, maxHeight);
  field.style.height = nextHeight + "px";
  field.classList.toggle("is-scrollable", field.scrollHeight > maxHeight);
}

$("clientMessage").addEventListener("input", event => {
  $("charCount").textContent = event.target.value.length.toLocaleString() + " / 12,000";
  resizeClientMessage();
});
resizeClientMessage();

$("analyseBtn").addEventListener("click", async () => {
  const rawMessage = $("clientMessage").value;
  $("errorBox").classList.add("hidden");
  if (rawMessage.trim().length < 20) {
    showError("Paste a client message with at least 20 non-space characters.");
    return;
  }
  $("analyseBtn").disabled = true;
  $("analyseBtn").textContent = "Analysing…";
  try {
    const created = await api("/api/projects", {
      method:"POST",
      body:JSON.stringify({message:rawMessage, title:$("projectTitle").value.trim() || null}),
    });
    if (!created.owner_token) throw new Error("The server did not return the project access token. This project cannot be resumed safely.");
    localStorage.setItem("briefthread_owner_" + created.id, created.owner_token);
    localStorage.setItem("briefthread_active_project", created.id);
    delete created.owner_token;
    activeProject = restoreSharePath(created);
    briefDirty = false;
    persistProject(activeProject);
    renderProject(activeProject);
  } catch (error) {
    showError(error.message);
  } finally {
    $("analyseBtn").disabled = false;
    $("analyseBtn").innerHTML = 'Analyse request <span>↗</span>';
  }
});

function renderFindings(id, items, emptyMessage) {
  $(id).innerHTML = items.length
    ? items.map(item => (
      '<div class="finding-item"><strong>' + esc(item.text || item.phrase) + '</strong>' +
      (item.explanation ? '<div>' + esc(item.explanation) + '</div>' : '') +
      (item.source_quote ? '<span class="source">Source: “' + esc(item.source_quote) + '”</span>' : '') +
      '</div>'
    )).join("")
    : empty(emptyMessage);
}

function renderProject(project) {
  $("workspace").classList.remove("hidden");
  $("workspaceNotice").classList.add("hidden");
  $("branchActivationNote").classList.add("hidden");
  $("projectHeading").textContent = project.title;
  const manualFallback = project.analysis.analysis_mode === "manual_fallback";
  $("summaryCard").innerHTML =
    '<strong>' + (manualFallback ? "Manual fallback — AI provider unavailable" : "AI-generated working summary — candidate only") + '</strong>' +
    '<p>' + esc(project.analysis.summary) + '</p>' +
    (project.analysis.analysis_warning ? '<p class="error">' + esc(project.analysis.analysis_warning) + '</p>' : '') +
    '<p class="quiet">This summary is not an approved requirement. Confirmed findings must be checked against the original wording.</p>';

  const originalMessage = $("originalMessageText");
  if (originalMessage) originalMessage.textContent = project.original_message || "";
  const analysis = project.analysis;
  $("confirmedCount").textContent = analysis.confirmed.length;
  $("ambiguousCount").textContent = analysis.ambiguous.length;
  $("missingCount").textContent = analysis.missing.length;
  $("conflictCount").textContent = analysis.conflicts.length;

  renderFindings("confirmedList", analysis.confirmed, "No explicitly confirmed requirements found.");
  renderFindings("ambiguousList", analysis.ambiguous, "No grounded ambiguities found.");
  renderFindings("missingList", analysis.missing, "No missing details identified.");
  renderFindings("conflictList", analysis.conflicts, "No conflicts identified.");

  $("interpretationList").innerHTML = analysis.ambiguous.length
    ? analysis.ambiguous.map(item =>
      '<article class="interpretation-card">' +
      '<span class="phrase">SOURCE PHRASE: ' + esc(item.phrase) + '</span>' +
      '<p class="source">“' + esc(item.source_quote) + '”</p>' +
      '<p class="quiet">' + esc(item.why_it_matters) + '</p>' +
      '<div class="option-grid">' +
      (item.interpretations || []).map(option =>
        '<div class="option"><strong>' + esc(option.label) + '</strong>' +
        '<p>' + esc(option.meaning) + '</p>' +
        '<div class="tags">' + (option.deliverables || []).map(value => '<span class="tag">' + esc(value) + '</span>').join("") + '</div>' +
        '<p><b>Dependencies:</b> ' + esc((option.dependencies || []).join(", ") || "None specified") + '</p>' +
        '<p><b>Acceptance criteria:</b> ' + esc((option.acceptance_criteria || []).join(" · ") || "To be confirmed") + '</p>' +
        '<span class="impact">Effort: ' + esc(option.effort || "medium") + '</span></div>'
      ).join("") +
      '</div></article>'
    ).join("")
    : empty("No alternative interpretations were generated.");

  renderQuestions(project.questions, project.decisions);
  renderReceipts(project);
  loadBrief();
  $("workspace").scrollIntoView({behavior:"smooth", block:"start"});
}

function renderQuestions(questions, decisions = []) {
  const activeQuestions = (questions || []).filter(question => question.active !== 0);
  const decisionIds = new Set((decisions || []).map(decision => decision.question_id));
  const openCount = activeQuestions.filter(question => !decisionIds.has(question.id)).length;
  const questionSummary = '<div class="question-list-summary"><strong>' + openCount +
    (openCount === 1 ? ' open question' : ' open questions') +
    '</strong><span>High-impact decisions first</span></div>';
  $("questionList").innerHTML = questionSummary + (activeQuestions.length
    ? activeQuestions.map(question => {
      const answers = (question.answers || []).map(answer =>
        '<div class="answer-row">' +
        '<div class="answer-meta">' + esc(answer.client_name) + ' · ' + esc(formatHistoryTime(answer.created_at)) + ' · <span class="answer-status">' + esc(answer.status) + '</span></div>' +
        (answer.status === "pending"
          ? '<textarea class="text-input edit-answer" data-answer="' + esc(answer.id) + '" rows="2" aria-label="Review or edit client answer">' + esc(answer.answer) + '</textarea>' +
            '<div class="review-actions"><button class="approve-btn" type="button" data-review="approve" data-answer="' + esc(answer.id) + '">Approve answer</button>' +
            '<button class="reject-btn" type="button" data-review="reject" data-answer="' + esc(answer.id) + '">Reject</button></div>'
          : '<p class="answer-body">' + esc(answer.answer) + '</p>') +
        '</div>'
      ).join("");

      return '<article class="question-card freelancer-question" data-question-card="' + esc(question.id) + '">' +
        '<div class="question-toolbar"><div class="impact">' + esc(question.impact) + ' IMPACT</div>' +
        '<div class="question-actions">' +
        (decisionIds.has(question.id) ? '<button class="small-btn" data-reopen="' + esc(question.id) + '">Reopen decision</button>' : '') +
        '<button class="small-btn" data-edit-toggle="' + esc(question.id) + '">Edit question</button>' +
        '<button class="small-btn danger-btn" data-remove-question="' + esc(question.id) + '">Remove</button>' +
        '</div></div>' +
        '<h3>' + esc(question.prompt) + '</h3><p class="rationale">' + esc(question.rationale) + '</p>' +
        (question.options || []).map(option => '<div class="source">• ' + esc(option) + '</div>').join("") +
        '<div class="question-editor hidden" data-question-editor="' + esc(question.id) + '">' +
        '<label>Question</label><input class="text-input" data-edit-prompt value="' + esc(question.prompt) + '">' +
        '<label>Why this matters</label><textarea class="text-input" rows="2" data-edit-rationale>' + esc(question.rationale) + '</textarea>' +
        '<label>Answer options (one per line)</label><textarea class="text-input" rows="3" data-edit-options' + (question.branch_phrase && !question.branch_label ? ' disabled' : '') + '>' + esc((question.options || []).join("\n")) + '</textarea>' + (question.branch_phrase && !question.branch_label ? '<small class="quiet">These options come from the deterministic decision rules and cannot be edited here.</small>' : '') +
        '<label>Priority</label><select class="text-input" data-edit-impact>' +
        ["high","medium","low"].map(level => '<option value="' + level + '"' + (question.impact === level ? " selected" : "") + '>' + level + '</option>').join("") +
        '</select><div class="review-actions"><button class="approve-btn" data-save-question="' + esc(question.id) + '">Save question</button>' +
        '<button class="small-btn" data-cancel-edit="' + esc(question.id) + '">Cancel</button></div></div>' +
        answers + '</article>';
    }).join("")
    : '<div class="empty-state-card"><strong>No active clarification questions</strong><p>New questions can appear when the freelancer approves an interpretation.</p></div>');

  $("questionList").querySelectorAll("[data-review]").forEach(button =>
    button.addEventListener("click", () => reviewAnswer(button.dataset.answer, button.dataset.review))
  );
  $("questionList").querySelectorAll("[data-edit-toggle]").forEach(button =>
    button.addEventListener("click", () => {
      const editor = $("questionList").querySelector('[data-question-editor="' + button.dataset.editToggle + '"]');
      editor.classList.toggle("hidden");
    })
  );
  $("questionList").querySelectorAll("[data-cancel-edit]").forEach(button =>
    button.addEventListener("click", () => {
      const editor = $("questionList").querySelector('[data-question-editor="' + button.dataset.cancelEdit + '"]');
      editor.classList.add("hidden");
    })
  );
  $("questionList").querySelectorAll("[data-save-question]").forEach(button =>
    button.addEventListener("click", () => saveQuestion(button.dataset.saveQuestion))
  );
  $("questionList").querySelectorAll("[data-remove-question]").forEach(button =>
    button.addEventListener("click", () => removeQuestion(button.dataset.removeQuestion))
  );
  $("questionList").querySelectorAll("[data-reopen]").forEach(button =>
    button.addEventListener("click", () => reopenDecision(button.dataset.reopen))
  );
}

function formatHistoryTime(value) {
  if (!value) return "Time not recorded";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toLocaleString();
}

function buildScopeImpactDelta(ambiguity, previousAnswer, currentAnswer) {
  if (!previousAnswer) return "First approved interpretation. No earlier approved choice exists for comparison.";
  if (!ambiguity) return "This decision is not mapped to a deterministic interpretation. Compare the previous and current scope manually.";

  const findOption = answer => (ambiguity.interpretations || []).find(option =>
    String(answer || "").toLowerCase().startsWith(String(option.label || "").toLowerCase())
  );
  const before = findOption(previousAnswer);
  const after = findOption(currentAnswer);
  if (!before || !after) {
    return "At least one answer is a custom or unmapped choice. No automatic scope delta is inferred; review the original wording and compare manually.";
  }

  const difference = (beforeItems, afterItems) => {
    const beforeSet = new Set(beforeItems || []);
    const afterSet = new Set(afterItems || []);
    return {
      added: [...afterSet].filter(item => !beforeSet.has(item)),
      removed: [...beforeSet].filter(item => !afterSet.has(item)),
    };
  };
  const deliverables = difference(before.deliverables, after.deliverables);
  const dependencies = difference(before.dependencies, after.dependencies);
  const criteria = difference(before.acceptance_criteria, after.acceptance_criteria);
  const lines = [
    "Previous choice: " + before.label + " (" + (before.effort || "unspecified") + " effort).",
    "Current choice: " + after.label + " (" + (after.effort || "unspecified") + " effort).",
  ];
  const appendDifference = (label, change) => {
    if (change.added.length) lines.push(label + " added: " + change.added.join(", "));
    if (change.removed.length) lines.push(label + " removed: " + change.removed.join(", "));
  };
  appendDifference("Deliverables", deliverables);
  appendDifference("Dependencies", dependencies);
  appendDifference("Acceptance criteria", criteria);
  if (before.effort !== after.effort) {
    lines.push("Effort changed: " + (before.effort || "unspecified") + " → " + (after.effort || "unspecified") + ".");
  }
  if (lines.length === 2) lines.push("No deterministic deliverable, dependency or acceptance-criteria changes were detected.");
  lines.push("Generated from the deterministic interpretation rules; freelancer must verify before estimating.");
  return lines.join("\n");
}

function renderReceipts(project) {
  const decisions = project.decisions || [];
  const activeQuestions = (project.questions || []).filter(question => question.active !== 0);
  const openQuestions = activeQuestions.filter(question =>
    !decisions.some(decision => decision.question_id === question.id)
  );
  const history = project.decision_history || [];
  const clientMessages = (project.questions || []).flatMap(question =>
    (question.answers || []).map(answer => ({...answer, question_prompt: question.prompt}))
  ).sort((a, b) => String(a.created_at || "").localeCompare(String(b.created_at || "")));

  if (!decisions.length && !history.length && !clientMessages.length) {
    $("receiptList").innerHTML = empty("No decision receipts yet. Client responses appear here only after freelancer approval.");
    return;
  }

  const currentReceipts = decisions.map(decision => {
    const question = (project.questions || []).find(item => item.id === decision.question_id);
    if (!question) return "";
    const ambiguity = (project.analysis.ambiguous || []).find(item =>
      question.branch_phrase?.toLowerCase() === item.phrase.toLowerCase()
    );
    const sourceQuote = ambiguity?.source_quote || project.original_message;
    const selectionHistory = history.find(item =>
      item.question_id === decision.question_id && item.answer_id === decision.answer_id
    );
    const answerAuthor = selectionHistory?.client_name || "Client";
    const reviewedBy = selectionHistory?.reviewed_by || "Freelancer";
    let impact = "This approved answer has not been mapped to a deterministic interpretation. Confirm affected deliverables before estimating.";
    if (ambiguity) {
      const matched = (ambiguity.interpretations || []).find(option =>
        decision.approved_answer.toLowerCase().startsWith(option.label.toLowerCase())
      );
      if (matched) {
        impact = "Deliverables: " + (matched.deliverables || []).join(", ") +
          "\nDependencies: " + (matched.dependencies || []).join(", ") +
          "\nEffort: " + (matched.effort || "not specified");
      }
    }
    const prior = history.filter(item =>
      item.question_id === decision.question_id && item.version < (decision.version || 1)
    );
    const previousApproved = prior
      .filter(item => item.approved_answer)
      .sort((a, b) => Number(b.version || 0) - Number(a.version || 0))[0];
    const scopeDelta = buildScopeImpactDelta(
      ambiguity,
      previousApproved?.approved_answer || "",
      decision.approved_answer
    );
    return '<article class="receipt-card"><div class="receipt-head"><h3>' + esc(question.prompt) + '</h3>' +
      '<span class="receipt-version">Receipt v' + esc(decision.version || 1) + '</span></div>' +
      '<div class="receipt-grid">' +
      '<div class="receipt-field"><small>Original wording</small><p>' + esc(sourceQuote) + '</p></div>' +
      '<div class="receipt-field"><small>Client response</small><p>' + esc(answerAuthor + ": " + (selectionHistory?.submitted_answer || decision.approved_answer)) + '</p></div>' +
      '<div class="receipt-field"><small>Freelancer-approved choice</small><p>' + esc(decision.approved_answer) + '</p></div>' +
      '<div class="receipt-field"><small>Reviewed by</small><p>' + esc(reviewedBy) + '</p></div>' +
      '<div class="receipt-field receipt-full"><small>Affected deliverables and dependencies</small><p>' + esc(impact) + '</p></div>' +
      '<div class="receipt-field receipt-full"><small>Scope impact delta</small><p>' + esc(scopeDelta) + '</p></div>' +
      '<div class="receipt-field receipt-full"><small>Unresolved questions</small><p>' + esc(openQuestions.map(item => item.prompt).join("\n") || "No unresolved questions.") + '</p></div>' +
      (prior.length ? '<div class="receipt-field receipt-full"><small>Previous decision versions</small><p>' +
        prior.map(item => "v" + item.version + " — " + item.status + ": " + item.submitted_answer).map(esc).join("\n") +
        '</p></div>' : '') +
      '</div><div class="receipt-head receipt-footer"><span class="receipt-status">✓ APPROVED BY FREELANCER</span>' +
      '<span class="quiet">' + esc(decision.approved_at || "") + '</span>' +
      '<button class="small-btn" data-reopen="' + esc(question.id) + '">Reopen decision</button></div></article>';
  }).join("");

  const messageTimeline = clientMessages.length
    ? '<section class="decision-history"><h3>Client message timeline</h3>' +
      clientMessages.map(item =>
        '<article class="history-item"><strong>' +
        esc(item.client_name || "Client") + ' · ' + esc(formatHistoryTime(item.created_at)) +
        ' · ' + esc(item.status || "submitted") + '</strong><p><b>In response to:</b> ' +
        esc(item.question_prompt) + '\n\n' + esc(item.answer) +
        '</p></article>'
      ).join("") + '</section>'
    : "";

  const historical = history.filter(item =>
    !decisions.some(decision => decision.question_id === item.question_id && decision.answer_id === item.answer_id)
  ).map(item => {
    const question = (project.questions || []).find(candidate => candidate.id === item.question_id);
    return '<article class="history-item"><strong>' + esc(question?.prompt || "Removed question") +
      ' · v' + esc(item.version) + ' · ' + esc(item.status) + '</strong><p>' +
      esc(item.client_name + ": " + item.submitted_answer) + '</p><small>Submitted ' + esc(formatHistoryTime(item.created_at)) + ' · reviewed ' + esc(formatHistoryTime(item.reviewed_at)) + ' by ' + esc(item.reviewed_by || "Freelancer") + '</small></article>';
  }).join("");

  $("receiptList").innerHTML = messageTimeline + (currentReceipts || "") + (historical
    ? '<section class="decision-history"><h3>Decision history</h3>' + historical + '</section>'
    : '');
  $("receiptList").querySelectorAll("[data-reopen]").forEach(button =>
    button.addEventListener("click", () => reopenDecision(button.dataset.reopen))
  );
}

async function reviewAnswer(answerId, action) {
  const editor = $("questionList").querySelector('[data-answer="' + answerId + '"].edit-answer');
  try {
    const before = new Set(activeProject.questions.map(question => question.id));
    const updated = await api(
      "/api/projects/" + activeProject.id + "/answers/" + answerId + "/review",
      {
        method:"POST",
        body:JSON.stringify({
          approved:action === "approve",
          edited_answer:editor ? editor.value : null,
        }),
      }
    );
    applyProjectUpdate(updated);
    const activated = updated.questions.filter(question =>
      !before.has(question.id) && question.active !== 0
    );
    if (action === "approve" && activated.length) {
      $("branchActivationNote").textContent =
        activated.length + " branch-specific follow-up question(s) are now active. Ask the client to refresh the same link.";
      $("branchActivationNote").classList.remove("hidden");
    }
  } catch (error) {
    showWorkspaceNotice(error.message, "error");
  }
}

async function reopenDecision(questionId) {
  try {
    const updated = await api(
      "/api/projects/" + activeProject.id + "/decisions/" + questionId + "/reopen",
      {method:"POST"}
    );
    applyProjectUpdate(updated);
    $("branchActivationNote").textContent =
      "Decision reopened. The old dependent questions have been retired. Ask the client to refresh the link and choose again.";
    $("branchActivationNote").classList.remove("hidden");
  } catch (error) {
    showWorkspaceNotice(error.message, "error");
  }
}

async function saveQuestion(questionId) {
  const editor = $("questionList").querySelector('[data-question-editor="' + questionId + '"]');
  try {
    const updated = await api(
      "/api/projects/" + activeProject.id + "/questions/" + questionId,
      {
        method:"PATCH",
        body:JSON.stringify({
          prompt:editor.querySelector("[data-edit-prompt]").value,
          rationale:editor.querySelector("[data-edit-rationale]").value,
          options:editor.querySelector("[data-edit-options]").value.split("\n"),
          impact:editor.querySelector("[data-edit-impact]").value,
        }),
      }
    );
    applyProjectUpdate(updated);
  } catch (error) {
    showWorkspaceNotice(error.message, "error");
  }
}

async function removeQuestion(questionId) {
  if (!window.confirm("Remove this question from the active workflow? Its decision history will be retained.")) return;
  try {
    const updated = await api(
      "/api/projects/" + activeProject.id + "/questions/" + questionId,
      {method:"DELETE"}
    );
    applyProjectUpdate(updated);
  } catch (error) {
    showWorkspaceNotice(error.message, "error");
  }
}

function formatBriefForEditing(markdown) {
  return String(markdown || "")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/^>\s?/gm, "")
    .replace(/^\s*[-*_]{3,}\s*$/gm, "")
    .replace(/^\s*[-*+]\s+\[ \]\s+/gm, "☐ ")
    .replace(/^\s*[-*+]\s+\[x\]\s+/gim, "☑ ")
    .replace(/^\s*[-*+]\s+/gm, "• ")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/__(.*?)__/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/_(.*?)_/g, "$1")
    .replace(/\[(.*?)\]\((https?:\/\/[^)]+)\)/g, "$1 ($2)")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

async function loadBrief(force = false) {
  if (!activeProject) return;
  if (briefDirty && !force) {
    $("briefStatus").textContent = "Manual edits kept · refresh to reload approved scope";
    return;
  }
  const button = $("refreshBrief");
  if (button) {
    button.disabled = true;
    button.textContent = "Refreshing…";
  }
  try {
    const result = await api("/api/projects/" + activeProject.id + "/brief");
    $("briefOutput").value = formatBriefForEditing(result.markdown);
    briefDirty = false;
    $("briefStatus").textContent = "Draft — review before sharing";
  } catch (error) {
    showWorkspaceNotice("The project brief could not be refreshed: " + error.message, "error");
    $("briefStatus").textContent = "Refresh failed";
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = "Refresh brief";
    }
  }
}

$("briefOutput").addEventListener("input", () => {
  briefDirty = true;
  $("briefStatus").textContent = "Manual edits · copy to keep them";
});
$("refreshBrief").addEventListener("click", () => loadBrief(true));

$("refreshProject").addEventListener("click", async () => {
  if (!activeProject) return;
  const button = $("refreshProject");
  button.disabled = true;
  button.textContent = "Refreshing…";
  try {
    const updated = await api("/api/projects/" + activeProject.id);
    applyProjectUpdate(updated);
    showWorkspaceNotice(
      "Client replies refreshed. Pending answers and decision history are up to date.",
      "success"
    );
  } catch (error) {
    showWorkspaceNotice("Could not refresh client replies: " + error.message, "error");
  } finally {
    button.disabled = false;
    button.textContent = "Refresh client replies";
  }
});
$("briefBtn").addEventListener("click", () =>
  $("briefSection").scrollIntoView({behavior:"smooth", block:"start"})
);

$("shareBtn").addEventListener("click", async () => {
  const url = shareUrlFor(activeProject || {});
  if (!url) {
    showWorkspaceNotice("Create a project before copying a client link.", "error");
    return;
  }
  revealShareLink(url);
  try {
    await navigator.clipboard.writeText(url);
    $("shareBtn").textContent = "Link copied ✓";
  } catch {
    $("shareBtn").textContent = "Link shown below";
  }
});

$("copyVisibleShareUrl").addEventListener("click", async () => {
  const url = $("shareUrlOutput").value;
  try {
    await navigator.clipboard.writeText(url);
    $("copyVisibleShareUrl").textContent = "Copied ✓";
  } catch {
    $("shareUrlOutput").focus();
    $("shareUrlOutput").select();
    $("copyVisibleShareUrl").textContent = "Select and copy";
  }
});

$("rotateShareBtn").addEventListener("click", async () => {
  if (!activeProject) return;
  if (!window.confirm("Replace the current client link? The old link will stop working, so share the new link with the client.")) return;
  const button = $("rotateShareBtn");
  button.disabled = true;
  button.textContent = "Replacing…";
  try {
    const result = await api(
      "/api/projects/" + activeProject.id + "/share-link/rotate",
      {method:"POST"}
    );
    activeProject.share_path = result.share_path;
    activeProject.share_url = location.origin + result.share_path;
    localStorage.setItem("briefthread_share_" + activeProject.id, result.share_path);
    revealShareLink(activeProject.share_url);
    try {
      await navigator.clipboard.writeText(activeProject.share_url);
      button.textContent = "New link copied ✓";
    } catch {
      button.textContent = "New link ready";
    }
  } catch (error) {
    showWorkspaceNotice(error.message, "error");
    button.textContent = "Replace client link";
  } finally {
    button.disabled = false;
  }
});

$("copyBrief").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("briefOutput").value);
    $("copyBrief").textContent = "Copied ✓";
  } catch {
    $("copyBrief").textContent = "Select and copy";
  }
});

async function restorePreviousProject() {
  let projectId = null;
  try {
    projectId = localStorage.getItem("briefthread_active_project");
  } catch {
    return;
  }
  if (!projectId) return;

  // Set the active id first so api() attaches the matching browser-held owner token.
  activeProject = {id: projectId};
  try {
    const restored = await api("/api/projects/" + encodeURIComponent(projectId));
    activeProject = restoreSharePath(restored);
    briefDirty = false;
    renderProject(activeProject);
    showWorkspaceNotice(
      "Your most recent project was restored from this browser. Keep this browser storage available to retain owner access.",
      "success"
    );
  } catch (error) {
    activeProject = null;
    showError(
      "The previous project could not be restored from this browser: " +
      error.message +
      " The owner token may be missing or invalid."
    );
  }
}

restorePreviousProject();

