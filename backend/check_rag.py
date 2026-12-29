"""Read-only retrieval smoke test. Optional stored essay replay by job UUID."""
import json
import sys
import subprocess
import re

from app.api.rag import SearchRequest, search
from app.db.database import SessionLocal
from app.jobs import Job, Message

topics = ["customer discovery", "founder-led sales", "roadmap prioritization", "activation growth"]
with SessionLocal() as db:
    if len(sys.argv)>1:
        job = db.get(Job,sys.argv[1])
        query = re.sub(r"create a ship 30 for 30 essay ", "", db.get(Message,job.user_message_id).content, flags=re.I)+" "
        rows = search(SearchRequest(query=query,top_k=10),db)["results"]
        answer = db.get(Message,job.result_message_id).content
        subprocess.run(["node","--input-type=module","-e", """
import {canonicalizeAndAnchorEssayCitations as apply,validateShip30Citations as check} from './index.js';
let input = '';
process.stdin.setEncoding('utf8');
for await(const chunk of process.stdin) input+=chunk;
const [answer,rows] = JSON.parse(input);
const {essay,episodeSources} = apply(answer,rows);
const result = check(essay,episodeSources);
console.log('Replay',result.valid,result.citations.length,result.uniqueSourceCount);
if(!result.valid) process.exitCode=1;
"""], cwd="../pi-agent",input=json.dumps([answer,rows]),text=True,check=True)
    for topic in ["product market fit"]+topics:
        rows = search(SearchRequest(query=topic,top_k=3),db)["results"]
        assert rows and all(all(row[k] for k in ("content","source_url","episode_title","chunk_id")) for row in rows)
        print(topic,rows[0]["episode_title"].encode("ascii","replace").decode(),flush=True)
