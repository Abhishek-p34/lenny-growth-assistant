
from sentence_transformers import SentenceTransformer, CrossEncoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transcript import TranscriptChunk


# Stage 1: Semantic embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")

# Stage 2: Cross-encoder reranking model
reranker = CrossEncoder(
    "cross-encoder/ms-marco-MiniLM-L-6-v2",
    max_length=512,
)



def search_transcripts(
    db: Session,
    query: str,
    top_k: int = 5,
    fast: bool = False,
):
    # Stage 1: Generate query embedding
    query_embedding = model.encode(
        query,
        normalize_embeddings=True,
    ).tolist()

    # Stage 2: Calculate vector distance
    distance = TranscriptChunk.embedding.cosine_distance(
        query_embedding
    )

    # Retrieve candidate chunks
    candidate_k = max(top_k * 3, 15) if fast else max(top_k * 10, 50)

    statement = (
        select(TranscriptChunk)
        .where(TranscriptChunk.embedding.is_not(None))
        .order_by(distance)
        .limit(candidate_k)
    )

    candidates = db.execute(statement).scalars().all()

    if not candidates:
        return []

    # Stage 3: Record vector ranking at chunk level
    vector_chunk_rank = {
        id(item): rank
        for rank, item in enumerate(candidates, start=1)
    }

    # Stage 4: CrossEncoder reranking
    pairs = [
        (query, item.content)
        for item in candidates
    ]

    scores = reranker.predict(
        pairs,
        batch_size=16,
        show_progress_bar=False,
    )

    cross_ranked = sorted(
        zip(candidates, scores),
        key=lambda item: float(item[1]),
        reverse=True,
    )

    # Record CrossEncoder ranking at chunk level
    cross_chunk_rank = {
        id(item): rank
        for rank, (item, score) in enumerate(
            cross_ranked,
            start=1,
        )
    }

    # Stage 5: Reciprocal Rank Fusion at chunk level
    rrf_k = 60
    fused_chunks = []

    for item in candidates:
        chunk_id = id(item)

        vector_position = vector_chunk_rank[chunk_id]
        cross_position = cross_chunk_rank[chunk_id]

        rrf_score = (
            1 / (rrf_k + vector_position)
            + 1 / (rrf_k + cross_position)
        )

        fused_chunks.append(
            (item, rrf_score)
        )

    # Stage 6: Sort individual transcript chunks
    fused_chunks.sort(
        key=lambda item: item[1],
        reverse=True,
    )

    # Return the highest-ranked transcript passages
    return [
        item
        for item, score in fused_chunks[:top_k]
    ]

