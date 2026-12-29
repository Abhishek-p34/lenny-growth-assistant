import os
from pathlib import Path

import requests
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.database import engine
from app.jobs import router as jobs_router
from app.api.rag import router as rag_router
from fastapi import FastAPI
from app.api.sessions import router as sessions_router
from app.api.messages import router as messages_router

app = FastAPI(
    title="Lenny Growth Assistant",
    description="AI-powered product and growth assistant",
    version="1.0.0",
)

app.include_router(sessions_router)
app.include_router(messages_router)
app.include_router(rag_router)
app.include_router(jobs_router)


@app.exception_handler(SQLAlchemyError)
async def database_failure(request, exc):
    return JSONResponse({"detail":"Database unavailable. Check /health."}, status_code=503)


@app.get("/health")
def health_check():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT id FROM generation_jobs LIMIT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "unavailable or schema missing"
    try:
        url = os.getenv("PI_AGENT_URL","http://127.0.0.1:9000/generate")
        pi = requests.get(url.rsplit("/",1)[0]+"/health", timeout=4).json()
    except (requests.RequestException, ValueError):
        pi = {"status":"unavailable"}
    ready = database == pi.get("status") == "ok"
    return JSONResponse(dict(status="ok" if ready else "degraded", database=database, pi=pi),
                        status_code=200 if ready else 503)


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2]/"frontend", html=True))
