"""Focused offline tests for the approved CPU model and its source contract."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from backend.examples.minilm_demo import DOCS, QUERIES
from backend.services import embeddings as model
from backend.services.document_chunker import chunk_document
from backend.services.document_loader import load_note


class EmbeddingTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        model.close_embeddings()

    def test_lazy_lifecycle_and_serial_inference(self):
        from backend.main import app, lifespan

        async def exercise():
            with patch.dict("os.environ", POSTGRES_PASSWORD="synthetic"):
                async with lifespan(app):
                    self.assertIsNone(model._session)
                    self.assertIsNone(model._tokenizer)
                    await model.embed_async(QUERIES[0])
                    self.assertIsNotNone(model._session)
                self.assertIsNone(model._session)
                self.assertIsNone(model._tokenizer)

        model.close_embeddings()
        asyncio.run(exercise())
        with ThreadPoolExecutor(max_workers=3) as pool:
            def call(_):
                vector = model.embed_query(QUERIES[0])
                return id(model._session), id(model._tokenizer), vector

            results = list(pool.map(call, range(3)))
        self.assertEqual(len({row[:2] for row in results}), 1)
        for _, _, vector in results:
            np.testing.assert_allclose(results[0][2], vector)

    def test_contract(self):
        rows = model._inputs(["network", "network requests"])
        self.assertEqual(rows["input_ids"].tolist(), [[101, 2897, 102, 0], [101, 2897, 11186, 102]])
        self.assertEqual(rows["attention_mask"].tolist(), [[1, 1, 1, 0], [1, 1, 1, 1]])
        self.assertFalse(rows["token_type_ids"].any())
        self.assertEqual(model.embed_chunk("word " * 254).shape, (384,))
        with self.assertRaises(model.InputError):
            model.embed_chunk("word " * 255)
        with self.assertRaises(model.InputError):
            model.embed_query("x " * 255)
        doc = load_note("Technical", "PostgreSQL_IDs " * 200)
        chunks = chunk_document(doc)
        self.assertEqual(chunks, chunk_document(doc))
        self.assertTrue(chunks[0].strategy_id.startswith("structure-v2"))
        self.assertGreater(len(chunks), 1)
        for c in chunks:
            self.assertEqual(c.text, doc.text[c.start:c.end])
            self.assertEqual(len(model.encode(c.text).ids), c.token_count + 2)
            self.assertLessEqual(c.token_count, 192)
            self.assertLessEqual(c.overlap_tokens, 32)

    def test_order_and_relevance(self):
        docs = model.embed_batch(DOCS[:4])
        self.assertEqual(docs.shape, (4, 384))
        self.assertTrue(np.isfinite(docs).all())
        np.testing.assert_allclose(np.linalg.norm(docs, axis=1), 1, atol=1e-5)
        for i, text in enumerate(DOCS[:4]):
            np.testing.assert_allclose(model.embed_chunk(text), docs[i], atol=1e-5)
        for i, query in enumerate(QUERIES[:2]):
            self.assertEqual((docs @ model.embed_query(query)).argmax(), i)

    def test_padding_and_invalid_outputs(self):
        hidden = np.zeros((1, 3, 384), dtype=np.float32)
        hidden[0, 0, 0] = 3
        hidden[0, 1, 1] = 4
        hidden[0, 2] = 99
        mask = np.array([[1, 1, 0]])
        np.testing.assert_allclose(model._pool(hidden, mask)[0, :2], [0.6, 0.8])
        for bad in (hidden[:, :, :1], np.zeros_like(hidden), hidden * np.nan,
                    np.full_like(hidden, np.inf)):
            with self.assertRaises(model.EmbeddingError):
                model._pool(bad, mask)

    def test_safe_errors(self):
        for items in ([], ["x"] * 5, [""], ["  "], [None]):
            with self.assertRaises(model.InputError):
                model.embed_batch(items)
        with self.assertRaises(model.InputError):
            model.embed_query("x" * 1001)
        model.close_embeddings()
        with patch.object(model, "ROOT", Path("/missing-private-assets")):
            with self.assertRaises(model.EmbeddingError) as error:
                model.embed_query("private")
            self.assertNotIn("private", str(error.exception))
        for failure in (MemoryError(), RuntimeError("private")):
            with patch.object(model, "_session_once", side_effect=failure):
                with self.assertRaises(model.EmbeddingError) as error:
                    model.embed_query("private")
                self.assertNotIn("private", str(error.exception))
        with patch.object(model, "_session") as session:
            session.run.side_effect = RuntimeError("private")
            with self.assertRaises(model.EmbeddingError) as error:
                model.embed_query("private")
            self.assertNotIn("private", str(error.exception))
