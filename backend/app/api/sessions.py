from pydantic import BaseModel, Field
from app.models.conversation import SessionMetadata
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.conversation import Session as ConversationSession

router = APIRouter(prefix="/api/sessions", tags=["Sessions"])


class SessionInfo(BaseModel):
    display_name: str = Field(min_length=1, max_length=80, pattern=r"\S")


@router.post("/")
def create_session(info: SessionInfo | None = None, db: Session = Depends(get_db)):
    session = ConversationSession()

    db.add(session)
    if info:
        db.flush()
        db.add(SessionMetadata(session_id=session.id, display_name=info.display_name.strip()))
    db.commit()
    db.refresh(session)

    return {
        "session_id": session.id,
        "created_at": session.created_at,
    }