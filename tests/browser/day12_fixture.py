"""Isolated Studio lab. Only local synthetic notes and responses."""
import json
import os
from threading import Event
from unittest.mock import patch

import uvicorn
from sqlalchemy.orm import sessionmaker

from backend.core.database import make_engine
from backend.main import app
from backend.models.draft import Base
from backend.services import knowledge, embeddings
from backend.services.document_loader import load_note
from backend.services.llm_service import LLMService
from tests.backend.test_api import report

NOTE = "PostgreSQL keeps row locks until the transaction ends. Waiting for an external API inside the transaction can prolong lock waits."
counts = dict(gemini=0, groq=0, judge=0, searches=0, grounded=0)
search = knowledge.search_candidates
resume = Event()


def prepare_lab():
    if os.getenv("POSTGRES_DB") != "pw12b4" or os.getenv("POSTGRES_HOST") != "/var/run/postgresql":
        raise RuntimeError("Isolated socket fixture required")
    engine = make_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        Base.metadata.create_all(conn)
    sessions = sessionmaker(engine)
    for title, text in [("Transaction notes", NOTE), ("Office lease", "Office parking spaces are assigned by floor.")]:
        knowledge.index_document(sessions, load_note(title, text))
    engine.dispose()


@app.get("/fixture/counts")
def counters():
    return counts


@app.post("/fixture/resume")
def release_lookup():
    resume.set()
    return True


def lookup(sessions, query, **kwargs):
    counts["searches"] += 1
    # Pause only the synthetic lab's first lookup so Chromium can inspect real SSE progress.
    if counts["searches"] == 1:
        resume.wait(12)
    if query.startswith("Offline fixture"):
        raise embeddings.EmbeddingError()
    return search(sessions, query, **kwargs)


def reply(role, prompt):
    counts[role] += 1
    data = json.loads(prompt.split("Payload:\n")[-1] if isinstance(prompt, str) else prompt.user)
    if "supporting_knowledge" in data:
        counts["grounded"] += 1
        assert data["supporting_knowledge"][0]["text"] == NOTE
        if role != "judge":
            assert data["writing_preferences"]["tone"] == "direct"
    if role == "judge":
        return json.dumps({"reviews": [report(c["candidate_id"], 7 if c["candidate_id"] == "draft-b" else 9)
                                       for c in data["candidates"]]})
    if "editor" in data:
        return "I moved the API call outside the PostgreSQL transaction. I still need to measure lock waits."
    return ("I moved an API call outside a PostgreSQL transaction.\n\n"
            "A slow network request can keep a row locked longer than expected. "
            "I still need to measure the impact on lock waits.")


if __name__ == "__main__":
    prepare_lab()
    with patch.object(LLMService, "generate_gemini", side_effect=lambda p, **kw: reply("judge" if kw.get("schema") else "gemini", p)), \
         patch.object(LLMService, "generate_groq", side_effect=lambda p, **kw: reply("groq", p)), \
         patch.object(knowledge, "search_candidates", side_effect=lookup):
        uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
