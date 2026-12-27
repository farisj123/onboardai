"use strict";
const $=id=>document.getElementById(id);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path,opts={}){const r=await fetch(path,{headers:{"Content-Type":"application/json"},...opts});
  const d=await r.json().catch(()=>({}));return{r,d};}
const path=location.pathname;
if(["/signup","/signin","/forgot"].includes(path)){
  $("auth").hidden=false;
  $("authtitle").textContent=path==="/signup"?"Create account":path==="/forgot"?"Forgot password":"Sign in";
  $("authbtn").textContent=$("authtitle").textContent;
  $("namelabel").hidden=path!=="/signup";
  $("codelabel").hidden=path!=="/forgot";
  $("pwlabel").firstChild.textContent=path==="/forgot"?"New password (after code arrives) ":"Password ";
}
$("authform").addEventListener("submit",async e=>{e.preventDefault();
  const email=$("email").value.trim(),password=$("password").value;
  if(path==="/forgot"&&!$("code").value.trim()){
    if(!email){$("authmsg").textContent="Please enter your registered email.";$("email").focus();return;}
    const{d}=await api("/api/forgot",{method:"POST",body:JSON.stringify({email})});
    $("authmsg").textContent=d.message||d.error||"";$("code").focus();return;}
  if(!email||!password){$("authmsg").textContent="Email and password are required.";return;}
  const endpoint=path==="/signup"?"/api/signup":path==="/forgot"?"/api/reset":"/api/signin";
  const{d}=await api(endpoint,{method:"POST",body:JSON.stringify(
    {name:$("name").value,email,password,code:$("code").value.trim()})});
  $("authmsg").textContent=d.message||d.error||"";
  if(d.message&&path!=="/forgot")setTimeout(()=>location.href="/",600);
  if(d.message&&path==="/forgot")setTimeout(()=>location.href="/signin",800);
});
async function loadStats(){const{d}=await api("/api/stats");
  $("stats").innerHTML=[["Plans",d.plans],["Ready",d.ready],["In progress",d.in_progress],["Registered users",d.users]]
    .map(([k,v])=>`<div class="stat"><b>${esc(v??0)}</b>${esc(k)}</div>`).join("");}
async function loadMe(){const{d}=await api("/api/me");
  if(d.user){$("authbox").innerHTML=`<span>${esc(d.user.name)} (${esc(d.user.role)})</span>
    <button class="btn" id="signout" type="button">Sign out</button>`;
    $("signout").onclick=async()=>{await api("/api/signout",{method:"POST",body:"{}"});location.href="/";};}
}
async function loadPlans(){const{r,d}=await api("/api/plans");
  if(r.status===401){$("plans").innerHTML="<p>Sign in to create and view onboarding plans.</p>";return;}
  $("plans").innerHTML=(d.plans||[]).map(p=>`<article class="plan">
    <h3>#${p.id} ${esc(p.starter)} — ${esc(p.role_title)}</h3>
    <p>${esc(p.department)} · ${esc(p.work_mode)} · Starts ${esc(p.start_date)} ·
    <b>${esc(p.status)}</b> · Readiness ${p.readiness}/100 · ${p.progress}% complete</p>
    ${(p.risks||[]).map(x=>`<p class="risk">⚠ ${esc(x)}</p>`).join("")}
    ${(p.recommendations||[]).map(x=>`<p class="ok">✓ ${esc(x)}</p>`).join("")}
    ${p.tasks.map((t,i)=>`<label class="task"><input type="checkbox" data-plan="${p.id}" data-index="${i}" ${t.done?"checked":""}>
      <span class="${t.done?"done":""}">${esc(t.title)} <small>(${esc(t.owner)} · ${esc(t.due)})</small></span></label>`).join("")}
    </article>`).join("")||"<p>No plans yet — create your first onboarding plan above.</p>";
  document.querySelectorAll("[data-plan]").forEach(box=>box.addEventListener("change",async()=>{
    await api("/api/plans/task",{method:"POST",body:JSON.stringify(
      {plan_id:Number(box.dataset.plan),index:Number(box.dataset.index)})});
    loadPlans();loadStats();loadNotes();}));
}
async function loadNotes(){const{r,d}=await api("/api/notes");
  if(r.status===401){$("notes").innerHTML="<p>Sign in for notifications.</p>";return;}
  $("notes").innerHTML=(d.notes||[]).map(n=>`<p><b>${esc(n.title)}</b><br>${esc(n.body)}</p>`).join("")
    ||"<p>No notifications yet.</p>";}
async function loadAudit(){const{r,d}=await api("/api/audit");
  $("auditlist").innerHTML=r.ok?(d.audit||[]).map(a=>
    `<p>${esc(new Date(a.created*1000).toLocaleString("en-GB"))} — ${esc(a.action)} — ${esc(a.detail)}</p>`).join("")
    ||"<p>No audit entries yet.</p>":`<p>${esc(d.error||"Please sign in to view the audit trail.")}</p>`;}
$("planform").addEventListener("submit",async e=>{e.preventDefault();
  const{d}=await api("/api/plans",{method:"POST",body:JSON.stringify({
    starter:$("starter").value,department:$("department").value,role_title:$("role_title").value,
    start_date:$("start_date").value,work_mode:$("work_mode").value,
    laptop_ready:$("laptop_ready").checked,manager_named:$("manager_named").checked})});
  $("planmsg").textContent=d.message||d.error||"";
  loadPlans();loadStats();loadNotes();loadAudit();});
$("chatform").addEventListener("submit",async e=>{e.preventDefault();
  const q=$("chatinput").value.trim();if(!q)return;
  $("chatlog").innerHTML+=`<div><b>You:</b> ${esc(q)}</div>`;$("chatinput").value="";
  const{d}=await api("/api/chat",{method:"POST",body:JSON.stringify({message:q})});
  $("chatlog").innerHTML+=`<div><b>OnboardAI:</b> ${esc(d.answer||d.error||"")}</div>`;});
$("refresh").onclick=()=>{loadPlans();loadStats();loadNotes();loadAudit();};
loadStats();loadMe();loadPlans();loadNotes();loadAudit();
setInterval(()=>{if(!document.hidden){loadStats();}},15000);
