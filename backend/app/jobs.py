"""Persistent queue. A worker holds a row lock only while claiming or publishing."""
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import requests
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Column, DateTime, ForeignKey, String, select, update
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, get_db
from app.models.conversation import Message, Session as Conversation

router = APIRouter(prefix="/api", tags=["Generation"])
log = logging.getLogger("jobs")
budget = int(os.getenv("JOB_SECONDS", "5400"))


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Job(Base):
    __tablename__ = "generation_jobs"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    session_id = Column(ForeignKey(Conversation.id), index=True, nullable=False)
    user_message_id = Column(ForeignKey(Message.id), unique=True, nullable=False)
    result_message_id = Column(ForeignKey(Message.id), unique=True)
    kind = Column(String, nullable=False)
    status = Column(String, default="queued", index=True)
    stage = Column(String, default="queued")
    error = Column(String)
    token = Column(String)
    created_at = Column(DateTime, default=now)
    started_at = Column(DateTime)
    updated_at = Column(DateTime, default=now, onupdate=now)
    completed_at = Column(DateTime)

    def public(self, db, result=False):
        return dict(job_id=self.id, session_id=self.session_id, format=self.kind,
                    user_message_id=self.user_message_id, status=self.status,
                    stage=self.stage, error=self.error, result_message_id=self.result_message_id,
                    status_url=f"/api/jobs/{self.id}",
                    answer=db.get(Message, self.result_message_id).content
                    if result and self.result_message_id else None)


def history_for(db, sid, before):
    rows = db.query(Message).filter(Message.session_id == sid, Message.id < before
                                    ).order_by(Message.id.desc()).limit(8).all()
    return [dict(role=m.role, content=m.content[:8000]) for m in reversed(rows)]


@router.get("/sessions/{sid}/jobs")
def list_jobs(sid: int, db: Session = Depends(get_db)):
    return [j.public(db) for j in db.query(Job).filter_by(session_id=sid).order_by(Job.created_at)]


@router.get("/jobs/{jid}")
def status(jid: str, db: Session = Depends(get_db)):
    job = db.get(Job, jid)
    if not job:
        raise HTTPException(404, "Unknown job")
    return job.public(db, True)


@router.post("/jobs/{jid}/retry", status_code=202)
def retry(jid: str, db: Session = Depends(get_db)):
    changed = db.execute(update(Job).where(Job.id == jid, Job.status == "failed")
                         .values(status="queued", stage="queued", error=None,
                                 started_at=None, completed_at=None, token=None))
    if not changed.rowcount:
        raise HTTPException(409, "Only failed jobs can be retried")
    db.commit()
    return status(jid, db)


def run_one():
    with SessionLocal.begin() as db:
        db.execute(update(Job).where(Job.status == "running", Job.started_at < now()-timedelta(seconds=budget))
                   .values(status="failed", stage="expired", error="Worker interrupted or timed out", completed_at=now()))
        job = db.scalar(select(Job).filter_by(status="queued").order_by(Job.created_at)
                        .limit(1).with_for_update(skip_locked=True))
        if not job:
            return False
        jid, token = job.id, str(uuid4())
        job.status, job.stage, job.token, job.started_at = "running", "connecting", token, now()
        payload = dict(message=db.get(Message, job.user_message_id).content,
                       history=history_for(db, job.session_id, job.user_message_id),
                       job_id=jid, format=job.kind, stream=True)

    started = time.monotonic()
    answer, error = None, "Pi unavailable. Check /health and retry."
    try:
        import json
        with requests.post(os.getenv("PI_AGENT_URL", "http://127.0.0.1:9000/generate"),
                           json=payload, stream=True, timeout=(5, budget)) as response:
            if response.status_code == 503:
                reason = response.json().get("error")
                if reason in {"model missing","Ollama unavailable","missing API key","unknown model"}:
                    error = reason
            response.raise_for_status()
            for line in response.iter_lines():
                if time.monotonic()-started > budget:
                    raise requests.Timeout()
                event = json.loads(line)
                if event.get("stage"):
                    with SessionLocal.begin() as db:
                        db.execute(update(Job).filter_by(id=jid, token=token, status="running")
                                   .values(stage=event["stage"]))
                if event.get("error"):
                    error = event["error"]
                    break
                if isinstance(event.get("answer"), str) and event["answer"].strip():
                    answer = event["answer"]
                    break
    except requests.Timeout:
        error = "Generation timed out"
    except (requests.RequestException, ValueError, AttributeError) as exc:
        log.warning("job=%s failure=%s", jid, type(exc).__name__)

    with SessionLocal.begin() as db:
        job = db.scalar(select(Job).filter_by(id=jid, token=token, status="running").with_for_update())
        if job:
            if answer:
                result = Message(session_id=job.session_id, role="assistant", content=answer)
                db.add(result)
                db.flush()
                job.result_message_id = result.id
            else:
                job.error = error
            job.completed_at = now()
            job.status = job.stage = "completed" if answer else "failed"
            log.info("job=%s status=%s seconds=%.2f", jid, job.status, time.monotonic()-started)
    return True


