const $=id=>document.getElementById(id);
const esc=value=>String(value??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const projectId=location.pathname.split("/").filter(Boolean).pop();
async function request(url,options={}){
 const r=await fetch(url,{headers:{"Content-Type":"application/json"},...options});
 const data=await r.json().catch(()=>({detail:"Unexpected response"}));
 if(!r.ok)throw new Error(data.detail||"Request failed");return data;
}
async function init(){
 try{
  const data=await request("/api/share/"+encodeURIComponent(projectId));
  $("clientProjectTitle").textContent=data.project_title;
  $("clientSummary").textContent=data.summary;
  $("clientQuestions").innerHTML=data.questions.length?data.questions.map(q=>'<article class="question-card client-question"><div class="impact">'+esc(q.impact)+' IMPACT</div><h3>'+esc(q.prompt)+'</h3><p class="rationale">'+esc(q.rationale)+'</p>'+(q.options||[]).map(o=>'<div class="option-hint">• '+esc(o)+'</div>').join("")+'<textarea rows="3" maxlength="2000" data-question="'+esc(q.id)+'" placeholder="Your answer…"></textarea></article>').join(""):'<div class="panel" style="padding:20px">There are no questions to answer yet.</div>';
  if(!data.questions.length)$("clientSuccess").classList.remove("hidden");
  const submit=document.createElement("button");submit.className="primary-btn";submit.textContent="Send answers to freelancer";submit.id="sendAnswers";
  $("clientQuestions").after(submit);submit.addEventListener("click",sendAnswers);
 }catch(e){$("clientProjectTitle").textContent="This clarification link is unavailable";$("clientError").textContent=e.message;$("clientError").classList.remove("hidden");}
}
async function sendAnswers(){
 const fields=[...document.querySelectorAll("[data-question]")].filter(el=>el.value.trim());
 if(!fields.length){$("clientError").textContent="Please answer at least one question before submitting.";$("clientError").classList.remove("hidden");return;}
 const button=$("sendAnswers");button.disabled=true;button.textContent="Sending…";
 try{
  for(const field of fields){
   await request("/api/share/"+encodeURIComponent(projectId)+"/answers/"+field.dataset.question,{method:"POST",body:JSON.stringify({client_name:$("clientName").value.trim()||"Client",answer:field.value.trim()})});
   field.disabled=true;
  }
  $("clientSuccess").classList.remove("hidden");$("clientError").classList.add("hidden");button.textContent="Answers sent ✓";
 }catch(e){$("clientError").textContent=e.message;$("clientError").classList.remove("hidden");button.disabled=false;button.textContent="Send answers to freelancer";}
}
init();
