const $=id=>document.getElementById(id);
const esc=value=>String(value??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const shareToken=location.pathname.split("/").filter(Boolean).pop();

async function request(url,options={}){
 const r=await fetch(url,{headers:{"Content-Type":"application/json"},...options});
 const data=await r.json().catch(()=>({detail:"Unexpected response"}));
 if(!r.ok)throw new Error(data.detail||"Request failed");
 return data;
}

async function init(){
 try{
  const data=await request("/api/share/"+encodeURIComponent(shareToken));
  $("clientProjectTitle").textContent=data.project_title;
  $("clientSummary").textContent=data.summary;
  $("clientAnalysisNote").textContent=data.analysis_mode==="manual_fallback"
   ? (data.analysis_warning||"Manual fallback is active. No AI analysis is available; review all suggested choices with the freelancer.")
   : "AI-generated working summary only. It does not approve or add requirements to the project scope.";
  const questions=data.questions||[];
  $("clientQuestionCount").textContent=questions.length===1 ? "1 question" : questions.length+" questions";
  $("clientQuestions").innerHTML=questions.length?questions.map((q,index)=>{
   const options=(q.options||[]).map(option=>
    '<label class="client-option"><input type="radio" name="choice-'+esc(q.id)+'" data-choice-for="'+esc(q.id)+'" value="'+esc(option)+'"><span>'+esc(option)+'</span></label>'
   ).join("");
   const branchQuestion=q.prompt.toLowerCase().includes("what do you mean by");
   return '<article class="question-card client-question" data-question-card="'+esc(q.id)+'"><div class="client-question-top"><span class="client-question-number">QUESTION '+String(index+1).padStart(2,"0")+'</span><div class="impact">'+esc(q.impact)+' IMPACT</div></div><h3>'+esc(q.prompt)+'</h3><p class="rationale">'+esc(q.rationale)+'</p>'+
    (options?'<div class="client-options">'+options+'</div>':'')+
    '<label class="client-answer-label" for="answer-'+esc(q.id)+'">Your answer <span class="optional">optional</span></label><textarea id="answer-'+esc(q.id)+'" class="text-input" rows="3" maxlength="2000" data-question="'+esc(q.id)+'" placeholder="'+(options?(branchQuestion?'Choose an interpretation or explain a different workflow…':'Select an option or add details…'):'Add your answer here…')+'"></textarea><p class="client-skip-note">Not sure yet? Leave this blank. The question will remain open.</p></article>';
  }).join(""):'<div class="panel client-empty"><div class="client-empty-icon">✓</div><h3>No open questions right now</h3><p class="quiet">The freelancer has no new questions for you at this stage. Refresh this page if they review a decision and request more detail.</p></div>';
  $("clientQuestions").hidden=false;
  if(questions.length){
   const submit=document.createElement("button");
   submit.className="primary-btn";
   submit.textContent="Send answers to freelancer";
   submit.id="sendAnswers";
   $("clientQuestions").after(submit);
   submit.addEventListener("click",sendAnswers);
  }
 }catch(e){
  $("clientProjectTitle").textContent="This clarification link is unavailable";
  $("clientError").textContent=e.message;
  $("clientError").classList.remove("hidden");
 }
}

async function sendAnswers(){
 const cards=[...document.querySelectorAll("[data-question-card]")].filter(card=>card.dataset.sent!=="true");
 const submissions=cards.map(card=>{
  const id=card.dataset.questionCard;
  const selected=card.querySelector('input[type="radio"]:checked')?.value||"";
  const notes=card.querySelector("textarea").value.trim();
  const answer=[selected,notes?(selected?"Additional details: "+notes:notes):""].filter(Boolean).join("\n");
  return {id,answer,card};
 }).filter(item=>item.answer.trim());
 if(!submissions.length){
  $("clientError").textContent="Choose an option or enter an answer before submitting.";
  $("clientError").classList.remove("hidden");
  return;
 }
 const button=$("sendAnswers");
 button.disabled=true;
 button.textContent="Sending…";
 try{
  for(const item of submissions){
   await request("/api/share/"+encodeURIComponent(shareToken)+"/answers/"+encodeURIComponent(item.id),{
    method:"POST",
    body:JSON.stringify({client_name:$("clientName").value.trim()||"Client",answer:item.answer})
   });
   item.card.dataset.sent="true";
   item.card.querySelectorAll("input,textarea").forEach(field=>field.disabled=true);
  }
  $("clientSuccess").textContent="Your answers have been sent. They remain pending until the freelancer reviews them. Refresh this link after approval to see any branch-specific follow-up questions.";
  $("clientSuccess").classList.remove("hidden");
  $("clientError").classList.add("hidden");
  button.textContent="Answers sent ✓";
 }catch(e){
  $("clientError").textContent=e.message;
  $("clientError").classList.remove("hidden");
  button.disabled=false;
  button.textContent="Send answers to freelancer";
 }
}
init();
