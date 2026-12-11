const $ = (id) => document.getElementById(id);
let activeProject = null;
const esc = (value = "") => String(value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const api = async (url, options={}) => {
  const ownerToken = activeProject?.id ? localStorage.getItem("briefthread_owner_"+activeProject.id) : null;
  const authHeaders = ownerToken ? {"X-Owner-Token":ownerToken} : {};
  const response = await fetch(url, {...options,headers:{"Content-Type":"application/json",...authHeaders,...(options.headers||{})}});
  const data = await response.json().catch(()=>({detail:"Unexpected server response."}));
  if (!response.ok) throw new Error(data.detail || "Something went wrong.");
  return data;
};
$("clientMessage").addEventListener("input", e => $("charCount").textContent = e.target.value.length.toLocaleString()+" / 12,000");
$("analyseBtn").addEventListener("click", async () => {
  const message = $("clientMessage").value.trim();
  $("errorBox").classList.add("hidden");
  if (message.length < 20) { showError("Paste a client message with at least 20 characters."); return; }
  $("analyseBtn").disabled = true; $("analyseBtn").textContent = "Analysing…";
  try {
    const created = await api("/api/projects", {method:"POST",body:JSON.stringify({message,title:$("projectTitle").value.trim()||null})});
    if(created.owner_token){
      localStorage.setItem("briefthread_owner_"+created.id,created.owner_token);
      delete created.owner_token;
    }
    activeProject = created;
    renderProject(activeProject);
  } catch (error) { showError(error.message); }
  finally { $("analyseBtn").disabled = false; $("analyseBtn").innerHTML = 'Analyse request <span>↗</span>'; }
});
function showError(message){$("errorBox").textContent=message;$("errorBox").classList.remove("hidden");}
function empty(label){return '<div class="empty">'+esc(label)+'</div>';}
function renderFindings(id,items,kind){
  $(id).innerHTML = items.length ? items.map(item => '<div class="finding-item"><strong>'+esc(item.text||item.phrase)+'</strong>'+(item.explanation?'<div>'+esc(item.explanation)+'</div>':'')+(item.source_quote?'<span class="source">Source: “'+esc(item.source_quote)+'”</span>':'')+'</div>').join("") : empty(kind);
}
function renderProject(p){
  $("workspace").classList.remove("hidden");
  $("projectHeading").textContent=p.title;
  const manualFallback=p.analysis.analysis_mode==="manual_fallback";
  $("summaryCard").innerHTML='<strong>'+(manualFallback?'Manual fallback — AI provider unavailable':'AI-generated working summary')+'</strong><p>'+esc(p.analysis.summary)+'</p>'+(p.analysis.analysis_warning?'<p class="error">'+esc(p.analysis.analysis_warning)+'</p>':'');
  const a=p.analysis;
  $("confirmedCount").textContent=a.confirmed.length;$("ambiguousCount").textContent=a.ambiguous.length;$("missingCount").textContent=a.missing.length;$("conflictCount").textContent=a.conflicts.length;
  renderFindings("confirmedList",a.confirmed,"No explicitly confirmed requirements found.");
  renderFindings("ambiguousList",a.ambiguous,"No grounded ambiguities found.");
  renderFindings("missingList",a.missing,"No missing details identified.");
  renderFindings("conflictList",a.conflicts,"No conflicts identified.");
  $("interpretationList").innerHTML=a.ambiguous.length?a.ambiguous.map(item=>'<article class="interpretation-card"><span class="phrase">SOURCE PHRASE: '+esc(item.phrase)+'</span><p class="source">“'+esc(item.source_quote)+'”</p><p class="quiet">'+esc(item.why_it_matters)+'</p><div class="option-grid">'+(item.interpretations||[]).map(opt=>'<div class="option"><strong>'+esc(opt.label)+'</strong><p>'+esc(opt.meaning)+'</p><div class="tags">'+(opt.deliverables||[]).map(x=>'<span class="tag">'+esc(x)+'</span>').join("")+'</div><p><b>Dependencies:</b> '+esc((opt.dependencies||[]).join(", ")||"None specified")+'</p><span class="impact">Effort: '+esc(opt.effort||"medium")+'</span></div>').join("")+'</div></article>').join(""):empty("No alternative interpretations were generated.");
  renderQuestions(p.questions);
  renderReceipts(p);
  loadBrief();
  $("workspace").scrollIntoView({behavior:"smooth",block:"start"});
}
function renderQuestions(questions){
  $("questionList").innerHTML=questions.length?questions.map(q=>{
    const answers=(q.answers||[]).map(answer=>'<div class="answer-row"><div class="answer-meta">'+esc(answer.client_name)+' · '+esc(answer.status)+'</div><div>'+esc(answer.answer)+'</div>'+(answer.status==="pending"?'<textarea class="text-input edit-answer" data-answer="'+esc(answer.id)+'" rows="2">'+esc(answer.answer)+'</textarea><div class="review-actions"><button class="approve-btn" data-review="approve" data-answer="'+esc(answer.id)+'">Approve answer</button><button class="reject-btn" data-review="reject" data-answer="'+esc(answer.id)+'">Reject</button></div>':'')+'</div>').join("");
    return '<article class="question-card"><div class="impact">'+esc(q.impact)+' IMPACT</div><h3>'+esc(q.prompt)+'</h3><p class="rationale">'+esc(q.rationale)+'</p>'+(q.options||[]).map(opt=>'<div class="source">• '+esc(opt)+'</div>').join("")+answers+'</article>';
  }).join(""):empty("No clarification questions were generated.");
  $("questionList").querySelectorAll("[data-review]").forEach(btn=>btn.addEventListener("click",()=>reviewAnswer(btn.dataset.answer,btn.dataset.review)));
}
function renderReceipts(project){
  const decisions=project.decisions||[];
  const open=(project.questions||[]).filter(q=>!(decisions||[]).some(d=>d.question_id===q.id));
  if(!decisions.length){
    $("receiptList").innerHTML=empty("No approved decisions yet. Client responses appear here only after freelancer approval.");
    return;
  }
  $("receiptList").innerHTML=decisions.map(decision=>{
    const question=(project.questions||[]).find(q=>q.id===decision.question_id);
    if(!question)return "";
    const ambiguity=(project.analysis.ambiguous||[]).find(item=>question.prompt.toLowerCase().includes(item.phrase.toLowerCase()));
    const quote=ambiguity?.source_quote||project.original_message;
    let impact="The approved answer has not been automatically mapped to a specific interpretation. Confirm affected deliverables before estimating.";
    if(ambiguity){
      const matched=(ambiguity.interpretations||[]).find(option=>
        decision.approved_answer.toLowerCase().includes(option.label.toLowerCase())||
        decision.approved_answer.toLowerCase().includes(option.meaning.toLowerCase())
      );
      if(matched) impact="Deliverables: "+(matched.deliverables||[]).join(", ")+"\nDependencies: "+(matched.dependencies||[]).join(", ")+"\nEffort: "+matched.effort;
      else impact="Possible scope branches: "+(ambiguity.interpretations||[]).map(option=>option.label+" — "+(option.deliverables||[]).join(", ")).join(" | ")+"\nThe approved free-text answer still needs mapping to one branch.";
    }
    return '<article class="receipt-card"><div class="receipt-head"><h3>'+esc(question.prompt)+'</h3><span class="receipt-version">Receipt v1</span></div><div class="receipt-grid"><div class="receipt-field"><small>Original wording</small><p>'+esc(quote)+'</p></div><div class="receipt-field"><small>Client choice approved</small><p>'+esc(decision.approved_answer)+'</p></div><div class="receipt-field receipt-full"><small>Affected deliverables and dependencies</small><p>'+esc(impact)+'</p></div><div class="receipt-field receipt-full"><small>Unresolved questions</small><p>'+esc(open.map(q=>q.prompt).join("\\n")||"No unresolved questions.")+'</p></div></div><div class="receipt-head" style="margin-top:12px"><span class="receipt-status">✓ APPROVED BY FREELANCER</span><span class="quiet">'+esc(decision.approved_at||"")+'</span></div></article>';
  }).join("");
}
async function reviewAnswer(answerId,action){
  const edited=$("questionList").querySelector('[data-answer="'+answerId+'"].edit-answer');
  try{
    const previousQuestionIds=new Set(activeProject.questions.map(question=>question.id));
    const updated=await api('/api/projects/'+activeProject.id+'/answers/'+answerId+'/review',{method:"POST",body:JSON.stringify({approved:action==="approve",edited_answer:edited?edited.value:null})});
    const shareUrl=activeProject.share_url;
    activeProject={...updated,share_url:shareUrl};
    renderQuestions(updated.questions);renderReceipts(activeProject);loadBrief();
    const activated=updated.questions.filter(question=>!previousQuestionIds.has(question.id));
    if(action==="approve"&&activated.length){
      $("branchActivationNote").textContent=activated.length+" branch-specific follow-up question(s) are now active. Ask the client to refresh the same link.";
      $("branchActivationNote").classList.remove("hidden");
    }
  }catch(e){alert(e.message);}
}
async function loadBrief(){
  if(!activeProject)return;
  try{$("briefOutput").value=(await api('/api/projects/'+activeProject.id+'/brief')).markdown;}
  catch(e){$("briefOutput").value="Could not load brief: "+e.message;}
}
$("refreshBrief").addEventListener("click",loadBrief);
$("briefBtn").addEventListener("click",()=>$("briefSection").scrollIntoView({behavior:"smooth"}));
$("shareBtn").addEventListener("click",async()=>{
  if(!activeProject?.share_url){showError("Create a project before copying its client link.");return;}
  try{await navigator.clipboard.writeText(activeProject.share_url);$("shareBtn").textContent="Link copied ✓";}
  catch{$("shareBtn").textContent=activeProject.share_url;}
});
$("rotateShareBtn").addEventListener("click",async()=>{
  if(!activeProject)return;
  const button=$("rotateShareBtn");
  button.disabled=true;
  button.textContent="Replacing…";
  try{
    const result=await api("/api/projects/"+activeProject.id+"/share-link/rotate",{method:"POST"});
    activeProject.share_url=result.share_url;
    await navigator.clipboard.writeText(result.share_url);
    button.textContent="New link copied ✓";
  }catch(error){
    showError(error.message);
    button.textContent="Replace client link";
  }finally{button.disabled=false;}
});
$("copyBrief").addEventListener("click",async()=>{
  try{await navigator.clipboard.writeText($("briefOutput").value);$("copyBrief").textContent="Copied ✓";}
  catch{$("copyBrief").textContent="Select and copy";}
});
