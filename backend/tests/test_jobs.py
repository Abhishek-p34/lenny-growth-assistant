import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock

os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkdtemp() + "/jobs.db"
from fastapi.testclient import TestClient
from app.main import app
from app.jobs import run_one, Base
from app.db.database import engine
import requests

Base.metadata.create_all(engine)
api = TestClient(app)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.url = "/api/sessions/%s/messages" % api.post("/api/sessions/").json()["session_id"]

    def send(self, text="Ship 30 on discovery"):
        return api.post(self.url, json={"role":"user","content":text})

    @patch("app.jobs.requests.post")
    def test_job(self, post):
        response = self.send()
        self.assertEqual(response.status_code, 202)
        post.assert_not_called()
        url = response.json()["status_url"]
        self.assertEqual(api.get(url).json()["status"], "queued")
        def events():
            yield b'{"stage":"drafting"}'
            self.assertEqual(api.get(url).json()["stage"], "drafting")
            self.assertFalse(run_one())
            yield b'{"answer":"full essay"}'
        post.return_value.__enter__.return_value.iter_lines.side_effect = events
        self.assertTrue(run_one())
        for _ in range(2):
            self.assertEqual(api.get(url).json()["answer"], "full essay")
        self.assertEqual(len(api.get(self.url).json()["messages"]), 2)
        self.assertEqual(api.post(url+"/retry").status_code, 409)

    @patch("app.jobs.requests.post", side_effect=requests.Timeout)
    def test_failure(self, post):
        url = self.send().json()["status_url"]
        run_one()
        self.assertEqual(api.get(url).json()["status"], "failed")
        self.assertEqual(len(api.get(self.url).json()["messages"]), 1)
        self.assertEqual(api.post(url+"/retry").status_code, 202)
        run_one()

    @patch("app.jobs.requests.post")
    def test_chat(self, post):
        post.return_value.json.return_value = dict(answer="saved")
        self.assertEqual(self.send("hello").json()["assistant_message"]["content"], "saved")
        self.assertEqual(post.call_args.kwargs["json"]["history"], [])
        other = api.post("/api/sessions/").json()["session_id"]
        self.assertEqual(api.get(f"/api/sessions/{other}/messages").json()["messages"], [])
        self.assertEqual(len(api.get(self.url).json()["messages"]), 2)
        post.side_effect = requests.ConnectionError
        self.assertEqual(self.send("again").status_code, 503)

    def test_validation(self):
        for bad in [{}, {"content":"hi"}, {"role":"user","content":" "}, {"role":"assistant","content":"hi"}]:
            self.assertEqual(api.post(self.url,json=bad).status_code,422)

    @patch("app.main.requests.get")
    def test_health(self, get):
        get.return_value.json.return_value = {"status":"ok"}
        self.assertEqual(api.get("/health").status_code,200)
        get.side_effect = requests.ConnectionError()
        self.assertEqual(api.get("/health").status_code,503)
        from sqlalchemy.exc import SQLAlchemyError
        with patch.object(engine,"connect",side_effect=SQLAlchemyError("sensitive detail")):
            self.assertEqual(api.get("/health").json()["database"],"unavailable or schema missing")
            r = api.get(self.url)
            self.assertEqual(r.status_code,503)
            self.assertNotIn("sensitive detail",r.text)

    def test_metadata(self):
        from app.models.conversation import SessionMetadata
        from app.db.database import SessionLocal
        r = api.post("/api/sessions/",json={"display_name":"Reviewer"})
        with SessionLocal() as db:
            self.assertEqual(db.get(SessionMetadata,r.json()["session_id"]).display_name,"Reviewer")

    def test_rag_contract(self):
        import types
        import sys
        module = types.ModuleType("app.rag.retriever")
        row = types.SimpleNamespace(id=7, episode_title="Discovery", guest="Guest",source_url="https://example.org",
                                    publish_date=None,chunk_index=2,content="Excerpt")
        module.search_transcripts = MagicMock(side_effect=[[row],[]])
        with patch.dict(sys.modules, {"app.rag.retriever":module}):
            for expected in [[7],[]]:
                data = api.post("/api/rag/search",json={"query":"discovery"}).json()
                self.assertEqual([x["chunk_id"] for x in data["results"]],expected)
            self.assertEqual(api.post("/api/rag/search",json={"query":"topic","top_k":99}).status_code,422)

    def test_expiry(self):
        from app.jobs import Job
        from app.db.database import SessionLocal
        from datetime import datetime
        data = self.send().json()
        with SessionLocal.begin() as db:
            job = db.get(Job,data["job_id"])
            job.status = "running"
            job.started_at = datetime(2000,1,1)
        self.assertFalse(run_one())
        self.assertEqual(api.get(data["status_url"]).json()["stage"],"expired")

    def test_empty_index(self):
        response = api.get("/api/rag/status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"chunks":0,"embedded":0,"linked_episodes":0})
