from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, select
from app.models.transcript import TranscriptChunk

from app.db.database import get_db



router = APIRouter(prefix="/api/rag", tags=["RAG"])


class SearchRequest(BaseModel):
    fast: bool = False
    query: str = Field(min_length=1, max_length=12000, pattern=r"\S")
    top_k: int = Field(default=5, ge=1, le=10)


@router.post("/search")
def search(request: SearchRequest, db: Session = Depends(get_db)):
    from app.rag.retriever import search_transcripts
    results = search_transcripts(
        db=db,
        query=request.query,
        top_k=request.top_k,
        fast=request.fast,
    )

    return {
        "query": request.query,
        "results": [
            {
                "chunk_id": result.id,
                "episode_title": result.episode_title,
                "guest": result.guest,
                "source_url": result.source_url,
                "publish_date": result.publish_date,
                "chunk_index": result.chunk_index,
                "content": result.content,
            }
            for result in results
        ],
    }
@router.get("/status")
def status(db: Session = Depends(get_db)):
    """Count indexed passages without loading embedding models or returning transcript text."""
    total, embedded, linked = db.execute(select(
        func.count(TranscriptChunk.id),
        func.count(TranscriptChunk.embedding),
        func.count(func.distinct(TranscriptChunk.source_url)).filter(TranscriptChunk.embedding.is_not(None)),
    )).one()
    return {"chunks": total, "embedded": embedded, "linked_episodes": linked}
