"""Offline synthetic demonstration. Run in a fresh capped Docker container."""
from pathlib import Path
import resource
from time import perf_counter

from backend.services import embeddings as model
from backend.services.document_loader import load_note
from backend.services.document_chunker import chunk_document

DOCS = (
    "Lessons learned while implementing asynchronous API requests. "
    "I used asyncio.gather to run independent HTTP calls in parallel.",
    "Understanding PostgreSQL transaction management. A rollback discards uncommitted changes.",
    "Using Docker Compose for local development. I linked services on a private network.",
    "In LangGraph I ran independent workflow branches in parallel before joining their results.",
    "When an LLM provider times out, I retry transient failures with a bounded backoff.",
    "During my first month as a team lead I learned to ask for feedback in one-on-ones.",
    "Rose bushes need sunlight and well-drained soil.",
)
QUERIES = (
    "How can I execute multiple network requests concurrently?",
    "How do I undo database changes before commit?",
    "How should I handle a temporary model API outage?",
    "What do roses need to grow?",
)


def timed(label, operation):
    start = perf_counter()
    value = operation()
    print(label, round((perf_counter() - start) * 1000, 2), "ms")
    return value


def main():
    baseline = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with model._lock:
        timed("cold tokenizer and session", lambda: (model._tokenizer_once(), model._session_once()))
    import numpy as np

    texts = [chunk_document(load_note(str(i), text))[0].text for i, text in enumerate(DOCS)]
    model.embed_query("warm up")
    q = timed("query", lambda: model.embed_query(QUERIES[0]))
    one = timed("single", lambda: model.embed_chunk(texts[0]))
    batch = timed("batch4", lambda: model.embed_batch(texts[:4]))
    docs = np.vstack([batch, model.embed_batch(texts[4:])])
    print("ids", model.encode(QUERIES[0]).ids)
    print("query", q.shape, q[:6], np.linalg.norm(q))
    print("A", one[:6], "norms", np.linalg.norm(docs, axis=1))
    for query in QUERIES:
        vector = model.embed_query(query)
        dots = docs @ vector
        cosine = dots / (np.linalg.norm(docs, axis=1) * np.linalg.norm(vector))
        print([(chr(65 + i), round(float(dots[i]), 5)) for i in np.argsort(-dots)],
              "delta", float(np.max(np.abs(cosine - dots))))
    model.embed_batch(["word " * 254] * 4)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print("KiB baseline peak delta", baseline, peak, peak - baseline)
    print("container peak bytes", Path("/sys/fs/cgroup/memory.peak").read_text().strip())
    model.close_embeddings()


if __name__ == "__main__":
    main()
