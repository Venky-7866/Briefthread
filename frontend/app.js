const $ = (id) => document.getElementById(id);
let activeProject = null;
const esc = (value = "") => String(value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const api = async (url, options={}) => {
  const response = await fetch(url, {headers:{"Content-Type":"application/json",...(options.headers||{})},...options});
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
    activeProject = await api("/api/projects", {method:"POST",body:JSON.stringify({message,title:$("projectTitle").value.trim()||null})});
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
  $("summaryCard").innerHTML='<strong>AI-generated working summary</strong><p>'+esc(p.analysis.summary)+'</p>';
  const a=p.analysis;
  $("confirmedCount").textContent=a.confirmed.length;$("ambiguousCount").textContent=a.ambiguous.length;$("missingCount").textContent=a.missing.length;$("conflictCount").textContent=a.conflicts.length;
  renderFindings("confirmedList",a.confirmed,"No explicitly confirmed requirements found.");
  renderFindings("ambiguousList",a.ambiguous,"No grounded ambiguities found.");
  renderFindings("missingList",a.missing,"No missing details identified.");
  renderFindings("conflictList",a.conflicts,"No conflicts identified.");
  $("interpretationList").innerHTML=a.ambiguous.length?a.ambiguous.map(item=>'<article class="interpretation-card"><span class="phrase">SOURCE PHRASE: '+esc(item.phrase)+'</span><p class="source">“'+esc(item.source_quote)+'”</p><p class="quiet">'+esc(item.why_it_matters)+'</p><div class="option-grid">'+(item.interpretations||[]).map(opt=>'<div class="option"><strong>'+esc(opt.label)+'</strong><p>'+esc(opt.meaning)+'</p><div class="tags">'+(opt.deliverables||[]).map(x=>'<span class="tag">'+esc(x)+'</span>').join("")+'</div><p><b>Dependencies:</b> '+esc((opt.dependencies||[]).join(", ")||"None specified")+'</p><span class="impact">Effort: '+esc(opt.effort||"medium")+'</span></div>').join("")+'</div></article>').join(""):empty("No alternative interpretations were generated.");
  renderQuestions(p.questions);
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
async function reviewAnswer(answerId,action){
  const edited=$("questionList").querySelector('[data-answer="'+answerId+'"].edit-answer');
  try{
    const updated=await api('/api/projects/'+activeProject.id+'/answers/'+answerId+'/review',{method:"POST",body:JSON.stringify({approved:action==="approve",edited_answer:edited?edited.value:null})});
    activeProject=updated;renderQuestions(updated.questions);loadBrief();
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
  if(!activeProject)return;
  const url=location.origin+"/share/"+activeProject.id;
  try{await navigator.clipboard.writeText(url);$("shareBtn").textContent="Link copied ✓";}
  catch{$("shareBtn").textContent=url;}
});
$("copyBrief").addEventListener("click",async()=>{
  try{await navigator.clipboard.writeText($("briefOutput").value);$("copyBrief").textContent="Copied ✓";}
  catch{$("copyBrief").textContent="Select and copy";}
});
