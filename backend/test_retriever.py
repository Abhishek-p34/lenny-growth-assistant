from app.db.database import SessionLocal
from app.rag.retriever import search_transcripts


def main():
    db = SessionLocal()

    query = "How do successful startups find product-market fit?"

    results = search_transcripts(
        db=db,
        query=query,
        top_k=5,
    )

    print(f"\nFound {len(results)} relevant chunks:\n")

    for index, result in enumerate(results, start=1):
        print("=" * 80)
        print(f"RESULT {index}")
        print(f"Episode: {result.episode_title}")
        print(f"Guest: {result.guest}")
        print(f"Source: {result.source_url}")
        print(f"\nContent:\n{result.content[:1000]}")
        print()

    db.close()


if __name__ == "__main__":
    main()