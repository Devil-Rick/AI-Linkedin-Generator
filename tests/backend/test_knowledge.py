"""Run only on the disposable Unix-socket fixture after the knowledge demo restart."""
from concurrent.futures import ThreadPoolExecutor
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from backend.core.database import make_engine
from backend.main import app
from backend.models.knowledge import documents, chunks
from backend.services import knowledge as kb
from backend.services.document_loader import load_note
from backend.services.embeddings import EmbeddingError


@unittest.skipUnless(os.getenv("POSTGRES_DB") == "pw11test" and
                     os.getenv("POSTGRES_HOST") == "/var/run/postgresql", "fixture DB required")
class KnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = make_engine()
        cls.sessions = sessionmaker(cls.engine)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def test_restart_and_ranking(self):
        hits = kb.search(self.sessions, "How can I execute multiple network requests concurrently?")
        self.assertEqual(hits[0]["filename"], "api.md")
        self.assertEqual(hits[0]["headings"], ["FastAPI", "Concurrent calls"])
        self.assertEqual(hits[0]["end_offset"] - hits[0]["start_offset"], len(hits[0]["text"]))
        self.assertNotIn("Containers", [h["title"] for h in hits])
        self.assertEqual(kb.search(self.sessions, "How did we shorten database lock waits?",
                                   top_k=1)[0]["title"], "Transactions")
        with patch.object(kb.embeddings, "embed_query", side_effect=AssertionError):
            self.assertEqual(kb.search(self.sessions, "none", document_ids=[uuid4()]), [])
        for args in (dict(top_k=0), dict(top_k=11), dict(min_similarity=1.1)):
            with self.assertRaises(ValueError):
                kb.search(self.sessions, "abc", **args)

    def test_atomic_failure(self):
        doc = load_note("Rollback", "rollback fixture " * 200)
        def interrupt(conn, cursor, statement, parameters, context, many):
            if statement.startswith("INSERT INTO knowledge_chunks"):
                raise RuntimeError("fixture failure")
        sa.event.listen(self.engine, "before_cursor_execute", interrupt)
        try:
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                kb.index_document(self.sessions, doc)
        finally:
            sa.event.remove(self.engine, "before_cursor_execute", interrupt)
        with patch.object(kb.embeddings, "embed_batch", return_value=[]):
            with self.assertRaises(EmbeddingError):
                kb.index_document(self.sessions, doc)
        with self.sessions() as session:
            self.assertIsNone(session.scalar(sa.select(documents.c.id).where(
                documents.c.raw_sha256 == doc.raw_sha256)))

    def test_duplicate_concurrency_and_compatibility(self):
        doc = load_note("Race", "Concurrently uploading an identical source.")
        original = kb.embeddings.embed_batch

        def observe(texts):
            self.assertEqual(self.engine.pool.checkedout(), 0)
            return original(texts)

        with patch.object(kb.embeddings, "embed_batch", side_effect=observe) as calls:
            with ThreadPoolExecutor(3) as pool:
                rows = list(pool.map(lambda _: kb.index_document(self.sessions, doc), range(3)))
            self.assertEqual(sum(created for _, created in rows), 1)
            self.assertEqual(len({row["id"] for row, _ in rows}), 1)
            self.assertEqual(calls.call_count, 1)
            uid = rows[0][0]["id"]
            hits = kb.search(self.sessions, "upload", document_ids=[uid])
            self.assertEqual([h["document_id"] for h in hits], [uid])
        with self.sessions.begin() as session:
            session.execute(documents.update().where(documents.c.id == uid).values(model_revision="old"))
        try:
            with self.assertRaises(kb.KnowledgeConflict):
                kb.search(self.sessions, "upload", document_ids=[uid])
            with self.assertRaises(kb.KnowledgeConflict):
                kb.index_document(self.sessions, doc)
        finally:
            self.assertTrue(kb.delete_document(self.sessions, uid))
        with self.sessions() as session:
            self.assertIsNone(session.scalar(sa.select(chunks.c.id).where(chunks.c.document_id == uid)))

    def test_api(self):
        with TestClient(app, base_url="http://localhost") as client:
            url = "/knowledge/documents"
            with patch.object(kb.embeddings, "embed_batch", side_effect=AssertionError), \
                    patch.object(kb.embeddings, "embed_query", side_effect=AssertionError):
                self.assertEqual(client.get(url).status_code, 200)
            headers = {"content-type": "application/pdf", "x-source-filename": "test.pdf",
                       "x-knowledge-authorized": "1"}
            self.assertIn("Invalid PDF", client.post(url, headers=headers, content=b"bad").text)
            headers.update({"content-type": "text/plain", "x-source-filename": "test.txt",
                            "x-document-title": "API%20title"})
            result = client.post(url, headers=headers, content=b"Test upload with a custom name.")
            self.assertEqual(result.status_code, 201)
            try:
                self.assertEqual(result.json()["title"], "API title")
            finally:
                client.delete(url + "/" + result.json()["id"])
            headers = {"content-type": "text/plain", "x-note-title": "Local"}
            body = b"Local fixture for API"
            self.assertEqual(client.post(url, headers=headers, content=body).status_code, 403)
            headers["x-knowledge-authorized"] = "1"
            self.assertEqual(client.get(url, headers={"origin": "https://example.org"}).status_code, 403)
            result = client.post(url, headers=headers, content=body)
            self.assertEqual(result.status_code, 201)
            uid = result.json()["id"]
            try:
                self.assertEqual(client.post(url, headers=headers, content=body).status_code, 200)
                self.assertEqual(client.get(url + "/" + uid).json()["id"], uid)
                self.assertIn(uid, [item["id"] for item in client.get(url).json()])
                request = {"query": "local", "document_ids": [uid]}
                self.assertEqual(client.post("/knowledge/search", json=request).json()[0]["text"],
                                 body.decode())
                with patch.object(kb.embeddings, "embed_query", side_effect=EmbeddingError("private")):
                    error = client.post("/knowledge/search", json=request)
                self.assertEqual(error.status_code, 503)
                self.assertNotIn("private", error.text)
            finally:
                self.assertEqual(client.delete(url + "/" + uid).status_code, 204)
