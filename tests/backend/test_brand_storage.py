"""Explicit, ordered stages for a fresh network-isolated PostgreSQL lab only."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Barrier
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.core.database import get_session, make_engine
from backend.examples.day10_style import STORIES
from backend.main import app
from backend.models.brand_dna import BrandDNA
from backend.schemas.brand_dna import BrandSettings

LAB = (os.getenv("POSTGRES_DB") == "postwave_day10_lab"
       and os.getenv("POSTGRES_HOST") == "127.0.0.1"
       and os.getenv("BRAND_DISPOSABLE") == "yes")
URL = "/brand-dna"
CONFIG = Config("backend/alembic.ini")
DRAFT = "00000000-0000-4000-8000-000000000010"
CREATE = dict(name="Notes", enabled=True, expected_version=0,
              settings={"explicit": {"tone": "direct", "preferred": ["private phrase"]},
                        "background": {"role": "private role"}})


def replacement(profile, **changes):
    settings = {k: profile[k] for k in BrandSettings.model_fields if k in profile}
    payload = dict(id=profile["id"], expected_version=profile["version"],
                   name=profile["name"], enabled=profile["enabled"], settings=settings)
    return {**payload, **changes}


def race(call):
    gate = Barrier(2)

    def start(i):
        gate.wait(timeout=10)
        return call(i).status_code

    with ThreadPoolExecutor(2) as pool:
        return sorted(pool.map(start, range(2)))


def draft_state(engine):
    with engine.connect() as connection:
        return {table: connection.execute(text(f"SELECT * FROM {table}")).all()
                for table in ("drafts", "draft_candidates", "draft_revisions", "draft_reviews")}


@unittest.skipUnless(LAB, "requires an explicitly disposable Day 10 lab")
class BrandStorage(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.logs = stack.enter_context(self.assertLogs("postwave", level="INFO"))
        self.providers = [stack.enter_context(patch("backend.routes.posts." + name))
                          for name in ("run_generation", "stream_generation", "review_candidates", "run_refinement")]
        self.client = stack.enter_context(TestClient(app, base_url="http://localhost:5173"))
        self.engine = make_engine()
        stack.callback(self.engine.dispose)
        self.providers.extend(stack.enter_context(patch("backend.services.llm_service.LLMService." + name))
                              for name in ("generate_gemini", "generate_groq", "_generate_writer"))
        self.assertEqual(self.client.get(URL, headers={"origin": "https://outside.invalid"}).status_code, 403)

    def tearDown(self):
        for provider in self.providers:
            provider.assert_not_called()
        logs = " ".join(self.logs.output)
        for secret in ("private phrase", "private role", "borrowed laptop", "private error"):
            self.assertNotIn(secret, logs)

    def test_1_upgrade(self):
        command.upgrade(CONFIG, "0001")
        payload = dict(create_key=DRAFT, title="Before migration", editor_text="Original",
                       form=dict(learning_text="A synthetic source", audience="Editors", style="Practical"))
        self.assertIn(self.client.post("/drafts", json=payload).status_code, (200, 201))
        before = draft_state(self.engine)
        self.assertTrue(before["draft_revisions"])
        command.upgrade(CONFIG, "0002")
        command.check(CONFIG)
        self.assertEqual(before, draft_state(self.engine))

    def test_2_api(self):
        client = self.client
        before = draft_state(self.engine)
        self.assertEqual(client.get(URL, headers={"origin": "https://outside.invalid"}).status_code, 403)
        self.assertIsNone(client.get(URL).json())
        for extra in ({"owner": "private role"}, {"expected_version": 2}, {"name": "a\x00b"},
                      {"settings": {"samples": STORIES}}):
            response = client.put(URL, json={**CREATE, **extra})
            self.assertEqual(response.status_code, 422)
            self.assertIn("x-request-id", response.headers)
            self.assertEqual(response.json(), {"detail": "Invalid Brand DNA request."})
        self.assertEqual(race(lambda _: client.put(URL, json=CREATE)), [201, 409])
        original = client.get(URL).json()
        self.assertEqual(original["version"], 1)
        self.assertEqual(original["background"]["role"], "private role")
        self.assertEqual(original["explicit"]["preferred"], ["private phrase"])

        def forbid_session():
            raise AssertionError("Analysis must not request a session")

        with patch.dict(app.dependency_overrides, {get_session: forbid_session}):
            for samples in (["a"] * 6, ["a" * 5001], ["a" * 4000] * 4):
                self.assertEqual(client.post(URL + "/analyze", json=dict(
                    permission=True, samples=samples)).status_code, 422)
            self.assertEqual(client.post(URL + "/analyze", json=dict(
                permission=False, samples=STORIES)).status_code, 422)
            limited = client.post(URL + "/analyze", json=dict(permission=True, samples=["Hi"]))
            self.assertEqual(limited.json()["status"], "insufficient_evidence")
            response = client.post(URL + "/analyze", json=dict(permission=True, samples=STORIES))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            analysis = response.json()
            self.assertEqual(analysis["samples"][0]["metrics"]["word_count"], 50)
            self.assertEqual(analysis["aggregate"]["patterns"]["closing_question"]["support"], 2)
        self.assertEqual(client.get(URL).json(), original)
        first, ending = analysis["suggestions"]
        payload = replacement(original, feedback=[dict(action="accept", suggestion=ending),
                              dict(action="modify", suggestion=first, value="frequent")])
        payload["settings"]["explicit"]["tone"] = "formal"
        self.assertEqual(race(lambda _: client.put(URL, json=payload)), [200, 409])
        saved = client.get(URL).json()
        self.assertEqual(saved["version"], 2)
        self.assertEqual(saved["explicit"]["tone"], "formal")
        self.assertEqual(saved["explicit"]["first_person"], "frequent")
        self.assertEqual(saved["approved"], [ending])
        with Session(self.engine) as db:
            row = db.scalar(select(BrandDNA))
            self.assertTrue(row.updated_at.tzinfo)
            self.assertEqual(row.settings, replacement(saved)["settings"])
            self.assertNotIn("borrowed laptop", str(row.settings))

        def fail_commit(session):
            raise SQLAlchemyError("private error")

        event.listen(Session, "before_commit", fail_commit)
        try:
            response = client.put(URL, json=replacement(saved, enabled=False))
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("private error", response.text)
        finally:
            event.remove(Session, "before_commit", fail_commit)
        self.assertEqual(client.get(URL).json(), saved)
        disabled = client.put(URL, json=dict(id=saved["id"], expected_version=2, enabled=False)).json()
        self.assertFalse(disabled["enabled"])
        self.assertEqual(disabled["approved"], [ending])
        enabled = client.put(URL, json=dict(id=saved["id"], expected_version=3, enabled=True)).json()
        self.assertTrue(enabled["enabled"])
        cleared = replacement(enabled)
        cleared["settings"]["approved"] = []
        current = client.put(URL, json=cleared).json()
        self.assertEqual(current["approved"], [])
        self.assertEqual(client.request("DELETE", URL, json=dict(
            id=original["id"], expected_version=1)).status_code, 409)
        self.assertEqual(client.request("DELETE", URL, json=dict(
            id=current["id"], expected_version=current["version"])).status_code, 204)
        self.assertIsNone(client.get(URL).json())
        fresh = client.put(URL, json={**CREATE, "feedback": [dict(action="accept", suggestion=ending)]}).json()
        self.assertNotEqual(fresh["id"], original["id"])
        self.assertEqual(fresh["version"], original["version"])
        self.assertEqual(client.put(URL, json=replacement(original)).status_code, 409)
        self.assertEqual(client.request("DELETE", URL, json=dict(
            id=original["id"], expected_version=1)).status_code, 409)
        self.assertEqual(client.get(URL).json(), fresh)
        self.assertEqual(before, draft_state(self.engine))

    def test_3_restart(self):
        result = self.client.get(URL)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["approved"][0]["value"], "question")
        self.assertEqual(result.json()["explicit"]["tone"], "direct")
        self.assertEqual(draft_state(self.engine)["drafts"][0].editor_text, "Original")
        with Session(self.engine) as db, db.begin():
            row = db.scalar(select(BrandDNA))
            row.settings = {"unexpected": "private error"}
        result = self.client.get(URL)
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private error", result.text)

    def test_4_downgrade(self):
        before = draft_state(self.engine)
        command.downgrade(CONFIG, "0001")
        self.assertFalse(inspect(self.engine).has_table("brand_dna"))
        self.assertEqual(before, draft_state(self.engine))
