"""Run from backend. Creates one persistent demo conversation, using local Ollama only."""
import os
import subprocess
import sys
import time
import requests

os.environ.update(LLM_PROVIDER="ollama", OLLAMA_MODEL="llama3.2:latest",
                  HF_HUB_OFFLINE="1", PI_AGENT_PORT="19000", RAG_TIMEOUT_MS="180000",
                  PI_AGENT_URL="http://127.0.0.1:19000/generate",
                  RAG_URL="http://127.0.0.1:18000/api/rag/search")
from app.jobs import Job
from app.db.database import engine

Job.__table__.create(engine, checkfirst=True)
base = "http://127.0.0.1:18000"
services = []
try:
    services.append(subprocess.Popen([sys.executable,"-m","uvicorn","app.main:app","--port","18000","--no-access-log"]))
    services.append(subprocess.Popen(["node","index.js"],cwd="../pi-agent"))
    for url in [base+"/docs","http://127.0.0.1:19000/health"]:
        for attempt in range(60):
            if any(p.poll() is not None for p in services):
                raise RuntimeError("Service exited")
            try:
                if requests.get(url, timeout=3).ok:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Startup timeout")
    sid = requests.post(base+"/api/sessions/").json()["session_id"]
    url = base+f"/api/sessions/{sid}/messages"
    start = time.monotonic()
    r = requests.post(url,json=dict(role="user",content="Create a Ship 30 for 30 essay on how founders find product market fit through customer discovery"),timeout=5)
    print("session",sid,r.status_code,"seconds",time.monotonic()-start,flush=True)
    assert r.status_code == 202
    job = base+r.json()["status_url"]
    print(job,flush=True)
    services.append(subprocess.Popen([sys.executable,"-m","app.worker"]))
    last = None
    while time.monotonic()-start < 5500:
        state = requests.get(job,timeout=10).json()
        if last != state["stage"]:
            last = state["stage"]
            print(last,round(time.monotonic()-start),flush=True)
        if state["status"] == "failed":
            raise RuntimeError(state["error"])
        if state["status"] == "completed":
            messages = requests.get(url).json()["messages"]
            assert len(messages)==2 and messages[-1]["content"]==state["answer"]
            print("Verified saved result",len(state["answer"].split()),"words")
            break
        time.sleep(3)
    else:
        raise TimeoutError()
finally:
    for p in services:
        p.terminate()
