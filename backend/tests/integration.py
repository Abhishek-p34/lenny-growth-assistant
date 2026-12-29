"""Run from backend. Real Pi SDK, fake model and retrieval, temporary database."""
import os
import subprocess
import sys
import threading
import tempfile
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

os.environ.update(DATABASE_URL="sqlite:///"+tempfile.mkdtemp()+"/test.db",
                  LLM_PROVIDER="ollama", OLLAMA_MODEL="llama3.2:latest",
                  OLLAMA_URL="http://127.0.0.1:19002", PI_AGENT_PORT="19001",
                  PI_AGENT_URL="http://127.0.0.1:19001/generate",
                  RAG_URL="http://127.0.0.1:19002/search")
sys.path.insert(0,os.getcwd())
from app.db.database import Base, engine
from app.main import app
from app.jobs import run_one
from fastapi.testclient import TestClient

line = "Founders interview customers about recurring onboarding friction before changing activation flows."
class Stub(BaseHTTPRequestHandler):
    def reply(self,data):
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        self.reply({"models":[{"name":"llama3.2:latest"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/search":
            return self.reply({"results":[dict(episode_title="Discovery",source_url="https://example.org/a",
                                                chunk_id=123,content=line)]})
        assert self.path == "/v1/chat/completions"
        assert "product and growth writer" in str(body["messages"][0])
        assert "pi-agent" not in str(body["messages"][0]).lower()
        prompt = str(body["messages"][-1])
        answer = "".join(chr(65+i//26)+chr(65+i%26)+" "+line+" [[SOURCE_1]]\n\n" for i in range(104))
        if "Reformat the previous" in prompt:
            answer = "<html><body><h1>Customer onboarding friction</h1></body></html>" if "static HTML" in prompt else "# Discovery and customer onboarding friction"
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        for delta,stop in [({"role":"assistant","content":answer},None),({},"stop")]:
            event = dict(id="test",object="chat.completion.chunk",model="llama3.2:latest",
                         choices=[dict(index=0,delta=delta,finish_reason=stop)])
            self.wfile.write(("data: "+json.dumps(event)+"\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    server = ThreadingHTTPServer(("127.0.0.1",19002),Stub)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    pi = subprocess.Popen(["node","index.js"],cwd="../pi-agent")
    try:
        api = TestClient(app)
        for _ in range(60):
            assert pi.poll() is None
            if api.get("/health").is_success:
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("Pi unhealthy")
        sid = api.post("/api/sessions/").json()["session_id"]
        url = f"/api/sessions/{sid}/messages"
        for kind, expected in [("essay","[Discovery](https://example.org/a)"),("html","<body"),("markdown","# Discovery")]:
            r = api.post(url,json=dict(role="user",content="discovery",format=kind))
            assert r.status_code == 202
            assert run_one()
            state = api.get(r.json()["status_url"]).json()
            assert state["status"]=="completed",state["error"]
            assert expected in state["answer"]
            assert api.get(url).json()["messages"][-1]["content"] == state["answer"]
            print("PASS",kind)
    finally:
        pi.terminate()
        server.shutdown()
