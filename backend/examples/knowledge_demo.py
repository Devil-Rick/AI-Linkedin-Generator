"""Synthetic data only. Run against the isolated pw11test database."""
import os
from io import BytesIO
from time import perf_counter

from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.core.database import make_engine
from backend.models.knowledge import chunks, documents
from backend.services.document_loader import load_file, load_note
from backend.services.knowledge import delete_document, index_document, search

NOTES = [
    ("API", "# FastAPI\n## Concurrent calls\nI used asyncio.gather in an async endpoint to run independent HTTP requests in parallel."),
    ("Transactions", "I moved a slow API call outside the PostgreSQL transaction to reduce lock waits."),
    ("Workflow", "In LangGraph I joined independent workflow branches before selecting the final draft."),
    ("Recovery", "When an LLM provider timed out I retried with backoff before switching to another provider."),
    ("Containers", "I deployed my application with Docker Compose and mounted a volume for local persistence."),
]
QUERIES = [
    "How can I execute multiple network requests concurrently?",
    "How did we shorten the time database locks were held?",
    "What soil is best for growing roses?",
]


def demo():
    if os.getenv("POSTGRES_DB") != "pw11test" or os.getenv("POSTGRES_HOST") != "/var/run/postgresql":
        raise RuntimeError("Use only the isolated fixture database.")
    engine = make_engine()
    sessions = sessionmaker(engine)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(documents)) == 0
    ids = []
    for name, text in NOTES:
        start = perf_counter()
        doc = load_file("api.md", BytesIO(text.encode())) if name == "API" else load_note(name, text)
        row, created = index_document(sessions, doc)
        assert created
        ids.append(row["id"])
        print(name, row["chunk_count"], round((perf_counter() - start) * 1000, 2), "ms")
    start = perf_counter()
    duplicate, created = index_document(sessions, doc)
    print("duplicate", created, duplicate["id"] == ids[-1], round((perf_counter()-start)*1000, 2))
    with sessions() as session:
        print("dimensions", session.execute(select(func.vector_dims(chunks.c.embedding),
              func.count()).group_by(func.vector_dims(chunks.c.embedding))).all())
    for query in QUERIES:
        start = perf_counter()
        hits = search(sessions, query, top_k=2)
        print(query, round((perf_counter() - start) * 1000, 2), "ms")
        for hit in hits:
            print(hit["title"], hit["ordinal"], hit["headings"], hit["start_offset"],
                  hit["end_offset"], round(hit["similarity"], 5), repr(hit["text"]))
    print("unrelated at 0.30", len(search(sessions, QUERIES[-1], min_similarity=0.30)))
    print("deleted", delete_document(sessions, ids[-1]))
    engine.dispose()


if __name__ == "__main__":
    demo()
