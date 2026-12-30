"""Offline selection checks. Only the isolated pw12b1 fixture receives synthetic notes."""
import os
from time import perf_counter
import unittest
from unittest.mock import patch

from sqlalchemy.orm import sessionmaker

from backend.core.database import make_engine
from backend.examples.knowledge_demo import NOTES, QUERIES
from backend.models.knowledge import documents
from backend.services import embeddings, knowledge, knowledge_context as ctx
from backend.services.document_loader import load_note
from backend.services.nlp_service import analyze_text


def hit(text, **extra):
    return dict(text=text, content_sha256=text, document_id=1, start_offset=0,
                end_offset=len(text), headings=[], page=2, similarity=0.4) | extra


class SelectionTests(unittest.TestCase):
    def test_no_work(self):
        with patch.object(embeddings, "encode") as encode:
            self.assertEqual(ctx.select_context(None, "Brief").status, "disabled")
            self.assertEqual(ctx.select_context(None, "Brief", enabled=True, document_ids=[]).status, "empty")
            encode.assert_not_called()

    def test_limits(self):
        self.assertIsNone(ctx.build_query("x " * 255))
        self.assertEqual(ctx.build_query("x " * 254), "x " * 254)
        self.assertIsNone(ctx.build_query("longword " * 120))
        source = "A colleague said PostgreSQL might help. I haven't confirmed it yet."
        self.assertEqual(ctx.build_query(source), source)
        long = source + " More context." * 100
        query = ctx.build_query(long, analyze_text(long))
        self.assertIn(source, query)
        self.assertIn(query, long)
        self.assertLessEqual(len(query), 1000)
        self.assertLessEqual(len(embeddings.encode(query).ids), 256)

    def test_budget(self):
        valid = hit("A small passage.")
        for title in ("x " * 570, "background " * 275):
            result = ctx.pack([hit("Important claim.", headings=[title]), valid], 0.4)
            self.assertEqual(result.passages, (valid,))
            self.assertEqual(result.wordpieces, len(embeddings.encode(result.evidence, special=False).ids))
        rows = [hit(str(i), document_id=i) for i in range(6)]
        self.assertEqual(ctx.pack(rows, 0.4).passages, tuple(rows[:3]))
        self.assertFalse(ctx.pack(rows, 0.41).evidence)

    def test_overlap(self):
        first = hit("A sentence with several useful technical details about retrieval.")
        duplicate = first | {"document_id": 2}
        overlapping = hit("Other text.", start_offset=5, end_offset=16)
        self.assertEqual(ctx.pack([first, duplicate, overlapping], 0.4).passages, (first,))

    def test_cumulative_budget(self):
        for word in ("test ", "background "):
            rows = [hit((word * 170) + str(i), document_id=i) for i in range(3)]
            # Distinct words avoid overlap filtering.
            rows[1] = hit(("code " if word == "test " else "experience ") * 170, document_id=1)
            rows[2] = hit("work " * 170, document_id=2)
            result = ctx.pack(rows, .40)
            self.assertEqual(len(result.passages), 2)
            self.assertLessEqual(len(result.evidence), 3000)
            self.assertLessEqual(result.wordpieces, 576)

    def test_failure(self):
        with patch.object(knowledge, "search_candidates", side_effect=embeddings.EmbeddingError):
            self.assertEqual(ctx.select_context(None, "Learned SQL", enabled=True).status, "unavailable")


@unittest.skipUnless(os.getenv("POSTGRES_DB") == "pw12b1" and
                     os.getenv("POSTGRES_HOST") == "/var/run/postgresql", "isolated fixture required")
class OfflineDemo(unittest.TestCase):
    def test_selection(self):
        engine = make_engine()
        self.addCleanup(engine.dispose)
        sessions = sessionmaker(engine)
        with sessions() as session:
            self.assertIsNone(session.execute(documents.select()).first())
        empty = ctx.select_context(sessions, QUERIES[0], enabled=True)
        self.assertEqual(empty.status, "empty")
        print("empty", empty.status)
        ids = {}
        for name, text in [*NOTES, ("Parallel", NOTES[0][1].splitlines()[-1] + " Both returned JSON.")]:
            row, _ = knowledge.index_document(sessions, load_note(name, text))
            ids[name] = row["id"]

        search, embed = knowledge.search_candidates, embeddings.embed_query

        def checked_embed(query):
            self.assertEqual(engine.pool.checkedout(), 0)
            return embed(query)

        def capture(*args, **kwargs):
            result = search(*args, **kwargs)
            hits.extend(result.hits)
            return result

        cases = {
            "learning": "I learned how asyncio.gather runs independent HTTP requests concurrently in FastAPI.",
            "unresolved": "Our team moved the API call outside the PostgreSQL transaction, but lock waits still haven't improved.",
            "locks": QUERIES[1],
            "long": "I reviewed our workflow branches and recorded the decisions. " * 22 +
                    "My colleague reported that LangGraph could join independent branches, but I haven't verified the final draft selection.",
            "irrelevant": "I learned how to negotiate a commercial office lease and calculate annual rental increases.",
            "overlap": QUERIES[0],
        }
        for name, brief in cases.items():
            hits = []
            profile = analyze_text(brief)
            with patch.object(knowledge, "search_candidates", side_effect=capture) as lookup, \
                    patch.object(embeddings, "embed_query", side_effect=checked_embed) as inference:
                start = perf_counter()
                result = ctx.select_context(sessions, brief, enabled=True, profile=profile)
                elapsed = (perf_counter() - start) * 1000
                lookup.assert_called_once()
                inference.assert_called_once()
            print(name, round(elapsed, 2), result.status, result.wordpieces, len(result.evidence),
                  [(h["title"], round(h["similarity"], 5)) for h in hits])
            print("kept", [[h["title"] for h in ctx.pack(hits, t).passages] for t in (.30, .35, .40)])
            if name == "long":
                self.assertTrue(result.shortened_query)
                query = inference.call_args.args[0]
                self.assertIn("My colleague reported", query)
                print("window", len(brief), len(query), len(embeddings.encode(query).ids))
            if name == "irrelevant":
                self.assertEqual(result.status, "no_relevant_context")
            if name == "locks":
                self.assertEqual(ctx.pack(hits, .30).passages[0]["title"], "Transactions")
                self.assertEqual([h["title"] for h in result.passages], ["Transactions"])
            if name in {"learning", "unresolved", "long"}:
                expected = {"learning": "API", "unresolved": "Transactions", "long": "Workflow"}
                self.assertEqual([p["title"] for p in result.passages], [expected[name]])
                print(repr(result.passages[0]["text"]))
            if name == "overlap":
                self.assertEqual(len(result.passages), 1)

        with sessions.begin() as session:
            session.execute(documents.update().where(documents.c.id == ids["Parallel"]).values(model_revision="0"*40))
        with self.assertRaises(knowledge.KnowledgeConflict):
            knowledge.search(sessions, QUERIES[0])
        mixed = ctx.select_context(sessions, QUERIES[0], enabled=True)
        self.assertTrue(mixed.excluded_versions)
        self.assertEqual(mixed.passages[0]["title"], "API")
        stale = ctx.select_context(sessions, QUERIES[0], enabled=True, document_ids=[ids["Parallel"]])
        self.assertEqual(stale.reason, "incompatible_revision")
        scoped = ctx.select_context(sessions, QUERIES[1], enabled=True, document_ids=[ids["Transactions"]], minimum=.30)
        self.assertEqual([h["title"] for h in scoped.passages], ["Transactions"])
