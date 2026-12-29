from pathlib import Path
import yaml


# Location of the transcript files
TRANSCRIPTS_DIR = Path("../data/transcripts/episodes")

# How many characters each chunk should contain
CHUNK_SIZE = 1500

# How much overlap between chunks
CHUNK_OVERLAP = 200


def load_transcript(file_path: Path):
    """Read a transcript and separate metadata from transcript text."""

    content = file_path.read_text(encoding="utf-8")

    # Transcript files contain YAML metadata between --- markers
    parts = content.split("---", 2)

    if len(parts) < 3:
        return {}, content

    metadata_text = parts[1]
    transcript_text = parts[2].strip()

    metadata = yaml.safe_load(metadata_text) or {}

    return metadata, transcript_text


def chunk_text(text: str):
    """Split transcript text into overlapping chunks."""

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
    transcript_files = list(
        TRANSCRIPTS_DIR.rglob("transcript.md")
    )

    print(f"Found {len(transcript_files)} transcripts.")

    total_chunks = 0

    for file_path in transcript_files:
        metadata, transcript_text = load_transcript(file_path)

        chunks = chunk_text(transcript_text)

        total_chunks += len(chunks)

    print(f"Created {total_chunks} chunks.")


if __name__ == "__main__":
    main()