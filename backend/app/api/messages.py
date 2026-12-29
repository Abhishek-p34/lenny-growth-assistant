import os
import re
from typing import Literal
from fastapi.responses import JSONResponse
from app.jobs import Job, history_for
import requests

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.conversation import Session as ConversationSession
from app.models.conversation import Message


router = APIRouter(
    prefix="/api/sessions",
    tags=["Messages"],
)


PI_AGENT_URL = os.getenv(
    "PI_AGENT_URL",
    "http://127.0.0.1:9000/generate",
)


class MessageCreate(BaseModel):
    role: Literal["user"]
    content: str = Field(min_length=1, max_length=8000, pattern=r"\S")
    format: Literal["chat","markdown","html","essay"] = "chat"


@router.post("/{session_id}/messages", responses={202: {"description":"Queued generation with job_id and status_url"}})
def create_message(
    session_id: int,
    message: MessageCreate,
    db: Session = Depends(get_db),
):
    # Check whether the session exists.
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.id == session_id)
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        )

    # Save user's message.
    new_message = Message(
        session_id=session_id,
        role=message.role,
        content=message.content,
    )

    db.add(new_message)
    db.flush()
    kind = message.format
    if kind == "chat" and re.search(r"ship\s*30|30 for 30", message.content, re.I):
        kind = "essay"
    if kind != "chat":
        job = Job(session_id=session_id, user_message_id=new_message.id, kind=kind)
        db.add(job)
        db.flush()
        payload = job.public(db)
        db.commit()
        return JSONResponse(payload, status_code=202)

    conversation_history = history_for(db, session_id, new_message.id)
    db.commit()

    # Send the question and conversation history to Pi.
    try:
        response = requests.post(
            PI_AGENT_URL,
            json={
                "message": message.content,
                "history": conversation_history,
            },
            timeout=600,
        )

        response.raise_for_status()

        data = response.json()

        ai_response = data.get("answer")

        if not ai_response:
            raise ValueError(
                "Pi Agent returned an empty answer."
            )

    except requests.exceptions.RequestException as exc:
        raise HTTPException(
            status_code=503,
            detail="Pi Agent unavailable or timed out. Check /health.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Invalid Pi response",
        ) from exc

    # Save AI response.
    ai_message = Message(
        session_id=session_id,
        role="assistant",
        content=ai_response,
    )

    db.add(ai_message)
    db.commit()
    db.refresh(ai_message)

    # Return both messages.
    return {
        "user_message": {
            "message_id": new_message.id,
            "session_id": session_id,
            "role": new_message.role,
            "content": new_message.content,
            "created_at": new_message.created_at,
        },
        "assistant_message": {
            "message_id": ai_message.id,
            "session_id": session_id,
            "role": ai_message.role,
            "content": ai_message.content,
            "created_at": ai_message.created_at,
        },
        "provider": data.get("provider", "ollama"),
        "model": data.get(
            "model",
            "llama3.2:latest",
        ),
    }


@router.get("/{session_id}/messages")
def get_messages(
    session_id: int,
    db: Session = Depends(get_db),
):
    # Check whether the session exists.
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.id == session_id)
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        )

    # Get all messages for this session.
    messages = (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(Message.id.asc())
        .all()
    )

    return {
        "session_id": session_id,
        "messages": [
            {
                "message_id": item.id,
                "session_id": item.session_id,
                "role": item.role,
                "content": item.content,
                "created_at": item.created_at,
            }
            for item in messages
        ],
    }