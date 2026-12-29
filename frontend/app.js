const $ = selector => document.querySelector(selector);
const el = (tag, text) => {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
};
const button = (text, action) => {
  const b = el("button", text);
  b.onclick = action;
  return b;
};
async function api(path, body, post=false) {
  const r = await fetch("/api/" + path, (post || body) ? {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
  } : undefined);
  const data = await r.json();
  if (!r.ok) throw Error(typeof data.detail === "string" ? data.detail : "Request failed (" + r.status + ")");
  return data;
}
function markdown(target, text) {
  const links = new Map();
  for (const line of text.split("\n")) {
    if (!line.trim()) continue;
    const heading = line.match(/^(#{1,6}) /);
    const row = el(heading ? "h"+heading[1].length : /^[-*] /.test(line) ? "li" : "p", "");
    const body = line.replace(/^(#{1,6}|[-*]) /,"");
    let pos = 0;
    for (const match of body.matchAll(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|\*\*(.+?)\*\*/g)) {
      row.append(body.slice(pos, match.index));
      if (match[3]) row.append(el("strong",match[3]));
      else {
        const a = el("a",match[1]);
        a.href = match[2];
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        if (!links.has(a.href)) links.set(a.href,{number:links.size+1,title:match[1]});
        const ref = links.get(a.href);
        a.className="cite";
        a.title=ref.title;
        a.setAttribute("aria-label",ref.title);
        a.textContent=ref.number;
        row.append(a);
      }
      pos = match.index + match[0].length;
    }
    row.append(body.slice(pos));
    target.append(row);
  }
  if (links.size) {
    const cards=el("div","");
    cards.className="sources";
    cards.append(el("strong","Sources"));
    for (const [href,ref] of links) {
      const link=el("a",ref.number+"  "+ref.title+" \u2197");
      Object.assign(link,{href,target:"_blank",rel:"noopener noreferrer"});
      cards.append(link);
    }
    target.append(cards);
  }
}
function preview(text, format) {
  $("aside").hidden = false;
  $("#docTitle").textContent=labels[format];
  $("#copy").onclick=()=>copy(text,$("#copy"));
  $("#download").onclick=()=>{
    const file=el("a","");
    // HTML is untrusted. Keep downloaded source inert by default.
    file.download=format==="html"?"document.html.txt":format+".md";
    file.href=URL.createObjectURL(new Blob([text],{type:"text/plain;charset=utf-8"}));
    file.click();
    setTimeout(()=>URL.revokeObjectURL(file.href),1000);
  };
  const view = $("article");
  view.replaceChildren();
  if (format === "essay") {
    const citations=[...text.matchAll(/\[[^\]]+\]\((https?:\/\/[^)\s]+)\)/g)];
    const words=text.replace(/\[\[SOURCE_\d+\]\]|\[[^\]]+\]\(https?:\/\/[^)\s]+\)/gi,"")
      .match(/[\p{L}\p{N}]+(?:['\u2019-][\p{L}\p{N}]+)*/gu)?.length || 0;
    const sources=new Set(citations.map(m=>m[1])).size;
    const stats=el("p",words.toLocaleString("en-US")+" words \u00b7 "+citations.length+" citations \u00b7 "+
      sources+(sources===1?" episode":" episodes"));
    stats.className="essay-stats";
    stats.title="Includes headings. Excludes citation labels and links.";
    view.append(stats);
  }
  if (format !== "html") return markdown(view,text);
  if (text.length > 100000 || !/<body\b/i.test(text) || /<(script|iframe|object|embed|meta|base|form|a|svg|link)\b/i.test(text)) {
    view.textContent = "Unsupported HTML. Request static HTML with inline CSS only.";
    return;
  }
  const frame = el("iframe","");
  frame.title = "Isolated HTML preview";
  frame.setAttribute("sandbox","");
  frame.referrerPolicy = "no-referrer";
  frame.srcdoc = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">' + text;
  view.append(frame);
}
$("#close").onclick = () => $("aside").hidden = true;
let sid, timer, version=0;
const sessions = JSON.parse(localStorage.lennySessions || "[]");
const titles = JSON.parse(localStorage.lennyTitles || "{}");
const pending=new Map();
const drafts=new Map();
const labels={chat:"Chat",essay:"Ship 30 essay",html:"HTML / CSS",markdown:"Markdown"};
const report=e=>$("#error").textContent=e.message;
const mobile=matchMedia("(max-width:1000px)");
const input=$("textarea");
const feed=$("#thread");
const section=$("section");
const modal=$("dialog");

function sidebar(show) {
  $("#rail").hidden=!show;
  $("#shade").hidden=!show || !mobile.matches;
  $("#toggle").setAttribute("aria-expanded",String(show));
}
sidebar(!mobile.matches && localStorage.rail!=="off");
mobile.onchange=()=>sidebar(!mobile.matches && localStorage.rail!=="off");
$("#toggle").onclick=()=>{
  sidebar($("#rail").hidden);
  if (!mobile.matches) localStorage.rail=$("#rail").hidden?"off":"on";
};
$("#shade").onclick=()=>sidebar(false);
function theme(dark) {
  document.documentElement.classList.toggle("dark",dark);
  $("#theme span").textContent=dark?"Light mode":"Dark mode";
  localStorage.theme=dark?"dark":"light";
}
theme(localStorage.theme==="dark");
$("#theme").onclick=()=>theme(localStorage.theme!=="dark");
document.addEventListener("keydown",e=>{
  if (e.key==="Escape" && !modal.open) {
    $("aside").hidden=true;
    if(mobile.matches) sidebar(false);
  }
});
async function copy(text,b) {
  try {
    await navigator.clipboard.writeText(text);
    const old=b.textContent;
    b.textContent="Copied";
    b.disabled=true;
    setTimeout(()=>{b.textContent=old;b.disabled=false;},1500);
  } catch {report(Error("Clipboard unavailable. Select and copy the text manually."));}
}
const nameOf=id=>titles[id] || "Chat "+id;
function list() {
  const q=$(".search input").value.toLowerCase();
  $("#chats").replaceChildren();
  $("#title").textContent=titles[sid] || "New chat";
  for(const id of sessions) {
    if(!nameOf(id).toLowerCase().includes(q)) continue;
    const row=el("div","");
    if(id===sid) row.className="active";
    const link=button(nameOf(id),()=>openChat(id));
    link.title=nameOf(id);
    const more=button("\u22ef",()=>manage(id));
    more.setAttribute("aria-label","Manage "+nameOf(id));
    row.append(link,more);
    $("#chats").append(row);
  }
  if(!$("#chats").childElementCount) $("#chats").append(el("p","No matching chats"));
}
$(".search input").oninput=list;
function saveList(){
  localStorage.lennySessions=JSON.stringify(sessions);
  localStorage.lennyTitles=JSON.stringify(titles);
  list();
}
function manage(id) {
  const field=$("dialog input");
  field.value=nameOf(id);
  $("#actionTitle").textContent="Manage chat";
  $("dialog p").textContent="Remove hides this conversation on this browser. Saved messages stay in the database.";
  $("#cancel").onclick=()=>modal.close();
  $("#rename").onclick=()=>{
    if (!field.value.trim()) return field.focus();
    titles[id]=field.value.trim();
    saveList();
    modal.close();
  };
  field.onkeydown=e=>{if(e.key==="Enter") $("#rename").click();};
  $("#remove").onclick=async()=>{
    if(!confirm("Remove "+nameOf(id)+" from this sidebar?")) return;
    if(id===sid && sessions.length===1) {
      try {await createChat();} catch(e){modal.close();report(e);return;}
    }
    sessions.splice(sessions.indexOf(id),1);
    delete titles[id];
    modal.close();
    saveList();
    if(id===sid) openChat(sessions[0]);
  };
  modal.showModal();
  field.select();
}
function empty(on) {
  section.classList.toggle("empty",on);
  $("#ideas").hidden=!on;
  if(on) feed.append($("#welcome").content.cloneNode(true));
}
function resize(){
  input.style.height="auto";
  input.style.height=input.scrollHeight+"px";
}
input.oninput=resize;
input.onkeydown=e=>{
  if(e.key==="Enter" && !e.shiftKey && !e.isComposing){
    e.preventDefault();
    $("#composer").requestSubmit();
  }
};
for (const card of $("#ideas").children) card.onclick=()=>{
  input.value=card.lastChild.textContent.trim();
  $("#kind").value=card.dataset.kind || "chat";
  resize();
  input.focus();
};
function updateClocks(){
  for(const node of document.querySelectorAll("#progress time")){
    const seconds=Math.max(0,Math.floor((Date.now()-Number(node.dataset.start))/1000));
    node.textContent=Math.floor(seconds/60)+":"+String(seconds%60).padStart(2,"0");
  }
}
setInterval(updateClocks,1000);
function progress(label,start) {
  const row=el("div",label);
  const clock=el("time","");
  clock.dataset.start=start;
  row.append(clock);
  $("#progress").append(row);
  updateClocks();
}
function busy(){
  $("#send").disabled=pending.has(sid);
  $("#hint").textContent=pending.has(sid)?"Waiting for a reply":"Shift + Enter for a new line";
}
async function refresh(scroll=false) {
  clearTimeout(timer);
  const v=++version;
  const root="sessions/"+sid;
  try {
    const jobs=await api(root+"/jobs");
    const {messages}=await api(root+"/messages");
    if(v!==version) return;
    const stick=scroll || section.scrollHeight-section.scrollTop-section.clientHeight<90;
    $("#progress").replaceChildren();
    feed.replaceChildren();
    empty(!messages.length && !pending.has(sid));
    const first=messages.find(m=>m.role==="user");
    if(first && !titles[sid] && sessions.includes(sid)) {
      titles[sid]=first.content.replace(/\s+/g," ").slice(0,62);
      saveList();
    }
    for(const m of messages) {
      const job=jobs.find(j=>j.result_message_id===m.message_id);
      const row=el("div","");
      row.className=m.role;
      if(m.role==="user") row.textContent=m.content;
      else if(job) {
        const open=button("Open "+labels[job.format]+"  \u2197",()=>preview(m.content,job.format));
        open.className="artifact";
        row.append(open);
      } else {
        markdown(row,m.content);
        const b=button("Copy answer",()=>copy(m.content,b));
        b.className="copy";
        row.append(b);
      }
      feed.append(row);
    }
    let polling=false;
    for(const job of jobs) {
      if(job.status==="failed") $("#progress").append(el("div",job.error),button("Retry "+job.format,async()=>{
        try {await api("jobs/"+job.job_id+"/retry",{});localStorage.removeItem("start-"+job.job_id);refresh();}
        catch(e){report(e);}
      }));
      if(["running","queued"].includes(job.status)) {
        const key="start-"+job.job_id;
        localStorage[key] ||= String(Date.now());
        progress(labels[job.format]+" \u00b7 "+job.stage+" \u00b7 Safe to leave",localStorage[key]);
        polling=true;
      } else localStorage.removeItem("start-"+job.job_id);
    }
    if(pending.has(sid)) progress("Working on your reply",pending.get(sid));
    if(polling) timer=setTimeout(()=>refresh(),3000);
    if(stick) section.scrollTop=section.scrollHeight;
  } catch(e) {
    if(v===version){report(e);timer=setTimeout(()=>refresh(),5000);}
  }
}
function openChat(id) {
  if(sid) drafts.set(sid,[input.value,$("#kind").value]);
  sid=Number(id);
  localStorage.lennySession=sid;
  if(mobile.matches) sidebar(false);
  list();
  $("aside").hidden=true;
  feed.replaceChildren();
  $("#progress").replaceChildren();
  $("#error").textContent="";
  [input.value,$("#kind").value]=drafts.get(sid)||["","chat"];
  resize();
  busy();
  refresh(true);
}
async function createChat(){
  const {session_id}=await api("sessions/",null,true);
  sessions.unshift(session_id);
  $(".search input").value="";
  saveList();
  openChat(session_id);
}
$("#create").onclick=()=>createChat().catch(report);
$("#composer").onsubmit=async e=>{
  e.preventDefault();
  const content=input.value.trim();
  if(!content || !sid || pending.has(sid)) return;
  const id=sid, format=$("#kind").value;
  pending.set(id,Date.now());
  busy();
  ++version;
  clearTimeout(timer);
  if(section.classList.contains("empty")) feed.replaceChildren();
  empty(false);
  const row=el("div",content);
  row.className="user";
  feed.append(row);
  input.value="";
  resize();
  $("#error").textContent="";
  progress("Working on your reply",pending.get(id));
  section.scrollTop=section.scrollHeight;
  try {
    const data=await api("sessions/"+id+"/messages",{content,role:"user",format});
    if(data.job_id) localStorage["start-"+data.job_id]=String(pending.get(id));
  } catch(err) {
    if(id===sid) {
      report(err);
      if(!input.value) input.value=content;
      resize();
    } else if(!drafts.get(id)?.[0]) drafts.set(id,[content,format]);
  } finally {
    pending.delete(id);
    busy();
    if(sid===id) refresh(true);
  }
};
const requested=Number(new URLSearchParams(location.search).get("session"));
if(Number.isSafeInteger(requested) && requested>0) {
  if(!sessions.includes(requested)) sessions.unshift(requested);
  saveList();
  history.replaceState(null,"","/");
  openChat(requested);
} else if(sessions.length) openChat(localStorage.lennySession || sessions[0]);
else $("#create").click();
async function health(){
  const badge=$("#provider");
  try {
    const h=await fetch("/health").then(r=>r.json());
    badge.classList.toggle("ready",h.status==="ok");
    badge.textContent=h.pi?.model ? h.pi.provider+" / "+h.pi.model.replace(/:latest$/,"") : "Service unavailable";
    badge.title=h.pi?.status || h.status;
    if(h.status==="degraded") badge.textContent+=" (offline)";
  } catch {badge.classList.remove("ready");badge.textContent="Offline";}
}
health();
setInterval(health,60000);
