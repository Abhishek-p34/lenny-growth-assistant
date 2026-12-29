import test from "node:test";
import assert from "node:assert/strict";
import {uniqueSourcesByUrl as group, canonicalizeAndAnchorEssayCitations as anchor,
  validateShip30Citations as check, generateShip30Essay as write} from "./index.js";
const content = "Founders interview customers about recurring onboarding friction before changing activation flows.";
const item = {content, source_url:"https://example.org/a", episode_title:"Discovery", chunk_id:7};
const other = {...item, source_url:"https://example.org/b", episode_title:"Growth"};
const validate = (text, rows=[item]) => {
  const {essay,episodeSources} = anchor(text,rows);
  return check(essay,episodeSources);
};
test("group preserves distinct excerpt IDs and excludes empty text",()=>{
  assert.deepEqual(group([item,item,{...item,content:"another",chunk_id:8}])[0].chunkIds,[7,8]);
  assert.deepEqual(group([{...item,content:""}]),[]);
});
test("marker and wrong title resolve to one retrieved URL",()=>{
  const result = validate(content+" [[SOURCE_1]]\n\n"+content+" [Typo](https://example.org/a)");
  assert.ok(result.valid);
  assert.equal(result.citations.length,2);
  assert.equal(result.uniqueSourceCount,1);
});
test("reject invented marker, URL, unsupported and ambiguous evidence",()=>{
  assert.throws(()=>validate(content+" [[SOURCE_8]]"));
  assert.throws(()=>validate(content+" [Discovery](https://example.org/x)"));
  assert.ok(!validate(content,[item,other]).valid);
  assert.ok(!validate("Weather predictions improve building construction costs. [[SOURCE_1]]").valid);
  assert.ok(!validate(content+" Increased by 98%. [[SOURCE_1]]").valid);
  assert.ok(!validate("No evidence",[]).valid);
});
test("empty evidence stops before model call",async()=>{
  await assert.rejects(write("topic",[]),/No usable/);
});

test("one call for long draft, at most two expansions for short draft",async()=>{
  let calls=0;
  const paragraph = i=>"Case"+String.fromCharCode(65+Math.floor(i/26),65+i%26)+" "+content+" [[SOURCE_1]]\n\n";
  const section=i=>Array.from({length:10},(_,j)=>paragraph(i*10+j)).join("");
  await write("topic",[item],async()=>{calls++;return Array.from({length:106},(_,j)=>paragraph(j)).join("")});
  assert.equal(calls,1);
  calls=0;
  await write("topic",[item],async()=>section(calls++));
  assert.equal(calls,3);
});

import {countWords, uniqueBlocks, insertSection, essayTopic} from "./index.js";
test("word count ignores citations and markup",()=>{
  assert.equal(countWords("## Start **today** [[SOURCE_1]] [A long name](https://example.org)"),2);
});
test("repeated paragraphs do not inflate length and the takeaway stays last",()=>{
  assert.equal(uniqueBlocks(content+" [[SOURCE_2]]",content+" [[SOURCE_1]]"),"");
  const draft="# Open\n\nA lesson\n\n## Next steps\n\nTry this tomorrow.";
  assert.equal(insertSection(draft,"## Practice\n\nWhat would you ask?").split("## ").at(-1),"Next steps\n\nTry this tomorrow.");
});
test("only use earlier discussion for an essay follow-up",()=>{
  const history=[{role:"user",content:"How do I sell?"},{role:"assistant",content:"Interview customers [Example](https://example.com)"}];
  assert.equal(essayTopic("Turn this into an essay",history),"How do I sell?\nInterview customers");
  assert.equal(essayTopic("Write a Ship 30 essay on pricing",history),"pricing");
});
test("stop expanding on duplicate addition",async()=>{
  let calls=0;
  const essay=await write("topic",[item],async()=>{calls++;return content+" [[SOURCE_1]]"});
  assert.equal(calls,2);
  assert.equal(countWords(essay),countWords(content));
});
import {providerStatus} from "./index.js";
test("provider health distinguishes missing keys, missing models and offline inference",async()=>{
  const local = request=>providerStatus("ollama","demo",{},null,request);
  assert.equal((await local(async()=>{throw Error()})).status,"Ollama unavailable");
  assert.equal((await local(async()=>({json:async()=>({models:[]})}))).status,"model missing");
  assert.equal((await local(async()=>({json:async()=>({models:[{name:"demo:latest"}]})}))).status,"ok");
  assert.equal((await providerStatus("anthropic","demo",{},null)).status,"missing API key");
  assert.equal((await providerStatus("anthropic","demo",{},"fixture")).status,"ok");
});

import {generateAnswer,excerptAnswer} from "./index.js";
test("greetings bypass retrieval even after a substantive question",async()=>{
  assert.match(await generateAnswer("hi",[{role:"user",content:"What is customer discovery?"}]),/^Hi!/);
});
test("fallback quotes only matching retrieved text and canonical metadata",()=>{
  assert.ok(excerptAnswer("customers onboarding friction",[item]).includes(content+'" [Discovery](https://example.org/a)'));
  assert.ok(!excerptAnswer("weather predictions",[item]).includes("https"));
});

import {lookup,focusRows,groundedChat,finishDocument} from "./index.js";
test("cache separates queries, bypasses essays and never stores empty results",async()=>{
  let calls=0;
  const request=async()=>({ok:true,json:async()=>({results:++calls===1?[]:[item]})});
  for(const fast of [true,true,true,false]) await lookup("onboarding",5,fast,request);
  await lookup("different",5,true,request);
  assert.equal(calls,4);
});
test("focused excerpt keeps metadata and relevant passage",()=>{
  const [row]=focusRows([{...item,content:"Intro. ".repeat(180)+content}],"onboarding friction");
  assert.ok(row.content.endsWith(content));
  assert.equal(row.chunk_id,7);
  assert.equal(row.content.length,660);
});
test("citation cannot carry an unrelated second sentence or substring number",()=>{
  const query="customers onboarding friction";
  const mixed=content+" Weather changes construction costs. [[SOURCE_1]]";
  assert.ok(!groundedChat(mixed,[item],query).includes("Weather"));
  assert.ok(!validate(content+" 8% [[SOURCE_1]]",[{...item,content:content+" 98%"}]).valid);
  assert.ok(groundedChat(content+" [[SOURCE_1]]",[item],query).includes("[Discovery]"));
});
test("documents preserve prior references and reject active markup and invented links",()=>{
  const prior="Customer discovery example [A & B](https://example.org/a)";
  assert.match(finishDocument("# Customer discovery","markdown",prior),/\[A & B\]/);
  assert.match(finishDocument("<body>Customer discovery</body>","html",prior),/A &amp; B/);
  assert.throws(()=>finishDocument("<body onclick='run()'>Customer discovery</body>","html",prior));
  assert.throws(()=>finishDocument("Customer discovery [False](https://example.org/no)","markdown",prior));
});

test("rejects off-topic HTML even with a relevant heading",()=>{
  assert.throws(()=>finishDocument("<body><h1>Customer discovery</h1><li>Read Pi documentation completely and follow links to related docs.</li></body>","html",content+" Customer discovery"),/Unrelated/);
});

test("narrow advice cannot become a blanket prohibition in chat or a document",()=>{
  const evidence="Founders should not act on feedback from many early customers. Listen closely to customers.";
  const line="Founders should not act on feedback from early customers.";
  assert.ok(!groundedChat(line+" [[SOURCE_1]]",[{...item,content:evidence}],"customer feedback").includes(line));
  assert.throws(()=>finishDocument("- "+line,"markdown",evidence),/Unrelated/);
  assert.ok(groundedChat(evidence.split(".")[0]+" [[SOURCE_1]]",[{...item,content:evidence}],"customer feedback").includes("[Discovery]"));
});
test("reject detail borrowed from a different episode",()=>{
  const mixed=content+" Prioritize onboarding friction in the roadmap. [[SOURCE_1]]";
  assert.ok(!groundedChat(mixed,[item,{...other,content:"Write your roadmap."}],"onboarding friction").includes("roadmap"));
});

test("safe HTML fragments get a styled body without permitting scripts",()=>{
  const fragment="<h1>Customer discovery</h1><p>Interview customers about onboarding friction.</p>";
  assert.match(finishDocument(fragment,"html",content),/^<body style=/);
  assert.throws(()=>finishDocument(fragment+"<script>alert(1)</script>","html",content),/Invalid artifact/);
});

test("reject project name leakage and normalize Markdown bullets",()=>{
  assert.throws(()=>finishDocument("# Pi-Agent Project Management\n"+content,"markdown",content),/Unrelated/);
  assert.equal(finishDocument("* "+content,"markdown",content),"- "+content);
});

import {writeDocument} from "./index.js";
test("only local off-topic documents get one bounded rewrite",async()=>{
  let calls=0;
  const writer=async()=>{calls++;return "Unrelated material about mountain hiking equipment."};
  await assert.rejects(writeDocument("prompt","markdown",content,writer,"ollama"),/Unrelated/);
  assert.equal(calls,2);
  await assert.rejects(writeDocument("prompt","markdown",content,writer,"anthropic"),/Unrelated/);
  assert.equal(calls,3);
});

import {prepareEssay} from "./index.js";
test("mixed attribution, loose markers and heading placement from the live draft",()=>{
  const rows=group([{...item,guest:"Jen Abel"},{...other,guest:"Jason Lemkin"}]);
  const draft="**A useful title**\n\nAs Jason Lemkin puts it, wrong speaker. (SOURCE_1)\n\n"+content+" (SOURCE_1)\n\n**Next steps**\n\nAsk a question.";
  const clean=prepareEssay(draft,rows);
  assert.equal(clean,"# A useful title\n\n"+content+" [[SOURCE_1]]\n\n## Next steps\n\nAsk a question.");
  assert.ok(!prepareEssay('A writer said "this is a fabricated quote from a transcript"',rows));
  assert.throws(()=>prepareEssay(content+" SOURCE_9",rows),/Malformed citation/);
  assert.match(prepareEssay(content+"\n\n[SOURCE_2]",rows),/\[\[SOURCE_2\]\]/);
});

import {cleanEssayClaims} from "./index.js";
test("discard ungrounded thresholds, orphaned headings and dangling references",()=>{
  const rows=group([item]);
  assert.equal(cleanEssayClaims("## Hiring\n\nSpend 20% on hiring.\n\n## Next\n\nAsk a customer.",rows),"## Next\n\nAsk a customer.");
  assert.equal(prepareEssay("In this example, the customer asks for a refund.",rows),"");
  assert.ok(prepareEssay('Try asking "When did this first become a problem?"',rows));
});

import {pruneRepetition} from "./index.js";
test("a different first word or new marker cannot disguise a looping paragraph",()=>{
  const line="But how can you tell if this matters? Ask customers which part of the conversation changed how they think about their decision. Then listen carefully for an explanation of what they intend to try next.";
  assert.equal(pruneRepetition(line+"\n\n"+line.replace("But","So")+" [[SOURCE_1]]"),line);
});
test("do not invent opposing methods based on two terms in an excerpt",async()=>{
  let pass=0;
  const draft=await write("topic",[item],async()=>{
    pass++;
    if(pass===1) return content+" [[SOURCE_1]]";
    if(pass===2) return "## The difference between founders and customers\n\n"+content.repeat(8);
    return "SKIP";
  });
  assert.equal(pass,3);
  assert.ok(!draft.includes("difference between"));
});
