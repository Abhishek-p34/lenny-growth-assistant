// Headless integration check. Only this test server supplies the fake API.
import http from "node:http";
import {spawn} from "node:child_process";
import {readFile,mkdtemp} from "node:fs/promises";
import {tmpdir} from "node:os";
import path from "node:path";

const test = String.raw`
{
// Simulate a first visit, pending job, refresh, and completed artifacts.
const tick = () => new Promise(r=>setTimeout(r,50));
async function waitFor(check) {
  for (let n=0;n<200;n++) {if(check()) return;await tick();}
  throw Error(String(check));
}
const find = q=>document.querySelector(q);
try {
  if(!sessionStorage.sent) {
    await waitFor(()=>find("#thread h1"));
    find("#ideas button:last-child").click();
    if(find("#kind").value!=="essay" || !find("textarea").value) throw Error("starter");
    find("#theme").click();
    if(!document.documentElement.classList.contains("dark")) throw Error("theme");
    find("#chats button+button").click();
    find("dialog input").value="Discovery";
    find("#rename").click();
    if(find("#title").textContent!=="Discovery") throw Error("rename");
    find("textarea").value="Ship 30";
    find("#send").click();
    await waitFor(()=>find("#progress").innerText.includes("drafting"));
    sessionStorage.sent="yes";
    location.reload();
  } else {
    await waitFor(()=>find("#thread button"));
    if(find("#title").textContent!=="Discovery" || !document.documentElement.classList.contains("dark")) throw Error("settings lost");
    find("#thread button").click();
    const frame = find("iframe");
    await tick();
    if(!frame || frame.getAttribute("sandbox")!=="" || frame.contentDocument!==null ||
       !frame.srcdoc.includes("default-src 'none'") || localStorage.touched || document.body.id) {
      throw Error("sandbox failed");
    }
    find("#close").click();
    document.querySelectorAll("#thread button")[1].click();
    if(find("article img") || !find("article a")) throw Error("unsafe Markdown");
    document.querySelectorAll("#thread button")[2].click();
    if(!find(".essay-stats")?.textContent.includes("5 words") ||
       !find(".essay-stats").textContent.endsWith("2 citations \u00b7 1 episode") ||
       document.querySelectorAll("article .sources a").length!==1) throw Error("essay counts");
    find("#close").click();
    find("#create").click();
    await waitFor(()=>find("#thread h1"));
    if(find("#thread button")) throw Error("stale chat");
    if(document.documentElement.scrollWidth>innerWidth) throw Error("horizontal overflow");
    find("#chats button+button").click();
    window.confirm=()=>true;
    find("#remove").click();
    await waitFor(()=>find("#thread button"));
    if(find("#title").textContent!=="Discovery") throw Error("remove");
    await fetch("/pass");
  }
} catch(e) {await fetch("/fail?"+encodeURIComponent(e.message));}
}
`;
let visits=0, sent=false, polls=0;
const server=http.createServer(async(req,res)=>{
  const url=req.url;
  if(url.startsWith("/fail")||url==="/pass"){
    res.end("done");
    finish(url);
    return;
  }
  if(["/","/app.js","/style.css"].includes(url)){
    const content=await readFile("frontend"+(url==="/"?"/index.html":url),"utf8");
    res.setHeader("Content-Type",url==="/"?"text/html":url==="/app.js"?"text/javascript":"text/css");
    res.end(url==="/app.js"?content+"\n"+test:content);
    return;
  }
  let data={};
  if(url==="/api/sessions/")data={session_id:++visits};
  if(url.endsWith("/jobs"))data=sent&&url.includes("/1/")?
    (++polls===1?[{status:"running",stage:"drafting",format:"essay"}]:
    [{status:"completed",result_message_id:2,format:"html"},{status:"completed",result_message_id:3,format:"markdown"},{status:"completed",result_message_id:4,format:"essay"}]):[];
  if(url.endsWith("/messages")){
    if(req.method==="POST")sent=true;
    data={messages:sent&&url.includes("/1/")?[
      {message_id:2,role:"assistant",content:'<body><img src=x onerror="parent.document.body.id=1;localStorage.touched=1"></body>'},
      {message_id:3,role:"assistant",content:"[Discovery](https://example.org) <img src=x>"},
      {message_id:4,role:"assistant",content:"## Try this\n\nAsk a customer [Discovery](https://example.org) [Discovery](https://example.org)"}]:[]};
  }
  res.end(JSON.stringify(data));
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=spawn(process.env.BROWSER_PATH||"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
 ["--headless","--window-size="+(process.env.TEST_SIZE||"1366,850"),"--disable-gpu","--no-first-run","--disable-background-networking","--user-data-dir="+await mkdtemp(path.join(tmpdir(),"lenny-browser-")),
 "http://127.0.0.1:"+server.address().port],{windowsHide:true,stdio:"ignore"});
const timeout=setTimeout(()=>finish("timeout"),60000);
function finish(result) {
  clearTimeout(timeout);
  console.log(result);
  browser.kill();
  server.close();
  server.closeAllConnections();
  process.exitCode=result==="/pass"?0:1;
}
