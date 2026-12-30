"""Run on the isolated Day 12 socket fixture only."""
import json
import os
import unittest
from contextlib import nullcontext
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import update

from backend.main import app
from backend.models.draft import Draft
from backend.models.knowledge import chunks
from backend.services import historical_knowledge as history, knowledge
from backend.schemas.knowledge import KnowledgeApplication
from backend.schemas.brand_dna import BrandProfile, Preferences
from tests.backend.test_api import report
from tests.backend.writer_transport import gemini_reply, groq_reply, offline_transport
from tests.browser.day12_fixture import prepare_lab, NOTE


@unittest.skipUnless(os.getenv("POSTGRES_DB") == "pw12b4" and os.getenv("POSTGRES_HOST") == "/var/run/postgresql",
                     "disposable fixture required")
class HistoricalKnowledge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare_lab()

    def test_saved_identity(self):
        brief = dict(learning_text="I moved an API request outside a PostgreSQL transaction to reduce lock waits.",
                     audience="Engineers", style="Practical")
        editor = "I moved the API request. This is my edit."

        def respond(request, body):
            self.assertEqual(app.state.sessions.kw["bind"].pool.checkedout(), 0)
            if body.get("generationConfig", {}).get("responseMimeType"):
                data = json.loads(body["contents"][0]["parts"][0]["text"])
                return gemini_reply(json.dumps({"reviews": [report(c["candidate_id"]) for c in data["candidates"]]}))
            return groq_reply() if request.url.host == "api.groq.com" else gemini_reply()

        with TestClient(app, base_url="http://localhost") as client, offline_transport(respond) as calls:
            brand = BrandProfile(name="Test", enabled=True, explicit=Preferences(tone="direct"))
            with patch("backend.routes.posts.brand_profiles.retrieve", return_value=brand):
                comparison = client.post("/generate-post", json=brief | {"use_knowledge": True, "personalize": True}).json()
            application = comparison["knowledge"]
            payload = dict(create_key=str(uuid4()), title="Local", editor_text=editor, form=brief,
                           generation_brief=brief, comparison=comparison)
            forged = application | {"evidence_hash": "0" * 64}
            invalid = payload | {"comparison": comparison | {"knowledge": forged}}
            self.assertEqual(client.post("/drafts", json=invalid).status_code, 422)
            self.assertEqual(client.post("/drafts", json=payload | {"generation_brief": brief | {"style":"Storytelling"}}).status_code, 422)
            saved = client.post("/drafts", json=payload).json()
            path = "/drafts/" + saved["id"]
            with app.state.sessions() as session:
                meta = session.get(Draft, UUID(saved["id"])).comparison_meta["knowledge"]
                self.assertNotIn(NOTE, json.dumps(meta))
                self.assertNotIn("receipt", meta)
                self.assertNotIn("headings", meta["references"][0])
                self.assertEqual(meta["settings"]["revision"], knowledge.REVISION)
            old = {k: v for k, v in comparison.items() if k != "knowledge"}
            legacy = client.post("/drafts", json=payload | {"comparison": old, "create_key": str(uuid4())})
            self.assertEqual(legacy.json()["comparison"], old)
            with patch.object(history, "_KEY", os.urandom(32)), \
                    patch.object(knowledge, "search_candidates", side_effect=AssertionError("unexpected lookup")):
                refreshed = client.get(path).json()["comparison"]["knowledge"]
                self.assertNotEqual(refreshed["receipt"], application["receipt"])
                self.assertEqual(client.post("/knowledge/references", json=application).status_code, 422)
                rows = client.post("/knowledge/references", json=refreshed).json()
                self.assertEqual(rows[0]["text"], NOTE)
                ref = refreshed["references"][0]
                self.assertEqual(ref["end_offset"] - ref["start_offset"], len(NOTE))
                self.assertEqual(len(calls), 3)
                current = brand.model_copy(update={"version": 2, "explicit": Preferences(tone="conversational")})
                with patch("backend.routes.posts.brand_profiles.retrieve", return_value=current):
                    refinement = client.post("/refine", json=dict(brief=brief, editor=editor, candidate_id="draft-b",
                        intention="Improve clarity", applied_style=saved["comparison"]["applied_style"], knowledge=refreshed))
                self.assertEqual(refinement.json()["status"], "preview_available")
                self.assertEqual(len(calls), 4)
                prompt = json.loads(calls[-1][1]["messages"][-1]["content"])
                self.assertEqual(prompt["editor"], editor)
                self.assertEqual(prompt["source"], brief["learning_text"])
                self.assertEqual(prompt["writing_preferences"]["tone"], "direct")
                review = client.post("/review-post", json=brief | {"post": editor, "knowledge": refreshed})
                self.assertEqual(review.json()["judge_status"], "reviewed")
                judge = json.loads(calls[-1][1]["contents"][0]["parts"][0]["text"])
                self.assertEqual(judge["supporting_knowledge"], prompt["supporting_knowledge"])
                # Simulate changed source data only inside a rolled-back transaction.
                with app.state.sessions() as session:
                    session.execute(update(chunks).where(chunks.c.id == UUID(ref["chunk_id"])).values(text=NOTE.swapcase()))
                    with self.assertRaises(HTTPException) as err:
                        history.resolve(lambda: nullcontext(session), KnowledgeApplication.model_validate(refreshed))
                    self.assertEqual(err.exception.status_code, 409)
            self.assertEqual(len(calls), 5)
