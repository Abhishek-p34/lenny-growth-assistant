import argparse
from pathlib import Path

import yaml
from sentence_transformers import SentenceTransformer
from sqlalchemy.orm import Session

from app.db.database import engine
from app.models.transcript import TranscriptChunk


TRANSCRIPTS_DIR = Path("../data/transcripts/episodes")

CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200

BATCH_SIZE = 32


def load_transcript(file_path: Path):
    content = file_path.read_text(encoding="utf-8")

    parts = content.split("---", 2)

    if len(parts) < 3:
        return {}, content

    metadata_text = parts[1]
    transcript_text = parts[2].strip()

    metadata = yaml.safe_load(metadata_text) or {}

    return metadata, transcript_text


def chunk_text(text: str):
    chunks = []

    start = 0

    while start < len(text):
        end = start + CHUNK_SIZE

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start = end - CHUNK_OVERLAP

    return chunks


def main():
    parser = argparse.ArgumentParser(description="Index episode folders from the transcript repository")
    parser.add_argument("--episodes", nargs="+", help="Only index these episode folder names")
    args = parser.parse_args()
    transcript_files = sorted(TRANSCRIPTS_DIR.rglob("transcript.md"))
    if args.episodes:
        selected = set(args.episodes)
        transcript_files = [p for p in transcript_files if p.parent.name in selected]
        missing = selected - {p.parent.name for p in transcript_files}
        if missing:
            parser.error("Missing transcript folders: " + ", ".join(sorted(missing)))
    if not transcript_files:
        parser.error("No episodes found. Check ../data/transcripts/episodes and run from backend.")
    print("Loading embedding model...")

    model = SentenceTransformer("all-MiniLM-L6-v2")

    print("Embedding model loaded.")


    print(f"Found {len(transcript_files)} transcripts.")

    db = Session(engine)

    total_chunks = 0

    try:
        for episode_number, file_path in enumerate(
            transcript_files,
            start=1
        ):
            metadata, transcript_text = load_transcript(file_path)

            chunks = chunk_text(transcript_text)

            if not chunks:
                continue

            episode_title = metadata.get(
                "title",
                file_path.parent.name
            )

            guest = metadata.get("guest")

            source_url = metadata.get("youtube_url")

            publish_date = metadata.get("publish_date")

            print(
                f"[{episode_number}/{len(transcript_files)}] "
                f"{episode_title} - {len(chunks)} chunks"
            )

            existing = db.query(TranscriptChunk.id).filter_by(
                episode_title=episode_title, source_url=source_url
            ).first()
            if existing:
                print("Already present, skipping episode")
                continue

            embeddings = model.encode(
                chunks,
                batch_size=BATCH_SIZE,
                show_progress_bar=False,
                normalize_embeddings=True,
            )

            for index, (chunk, embedding) in enumerate(
                zip(chunks, embeddings)
            ):
                record = TranscriptChunk(
                    episode_title=episode_title,
                    guest=guest,
                    source_url=source_url,
                    publish_date=str(publish_date)
                    if publish_date
                    else None,
                    chunk_index=index,
                    content=chunk,
                    embedding=embedding.tolist(),
                )

                db.add(record)

            db.commit()

            total_chunks += len(chunks)

            print(
                f"Saved {len(chunks)} chunks. "
                f"Total: {total_chunks}"
            )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    print()
    print(
        f"Embedding ingestion complete. "
        f"Total chunks saved: {total_chunks}"
    )


if __name__ == "__main__":
    main()