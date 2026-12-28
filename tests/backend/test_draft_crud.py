import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from backend.main import app
from backend.models.draft import Draft, DraftCandidate, DraftReview, DraftRevision


@unittest.skipUnless(os.getenv("POSTGRES_DB", "").startswith("postwave_b2_lab_"), "requires disposable schema")
class DraftCrudTest(unittest.TestCase):
    def test_local_workflow(self):
        with ExitStack() as stack:
            client = stack.enter_context(TestClient(app, base_url="http://localhost:5173"))
            providers = [stack.enter_context(patch("backend.routes.posts." + name))
                         for name in ("run_generation", "stream_generation", "review_candidates", "run_refinement")]
            brief = dict(learning_text="A synthetic source", audience="Editors", style="Practical")
            key = str(uuid4())
            payload = dict(create_key=key, title=key + "%_", form=brief, editor_text="Original")
            self.assertEqual(client.get("/drafts", headers={"origin": "https://outside.invalid"}).status_code, 403)

            def race(call):
                gate = Barrier(2)
                def start(i):
                    gate.wait()
                    return call(i)
                with ThreadPoolExecutor(2) as pool:
                    return list(pool.map(start, range(2)))

            results = race(lambda _: client.post("/drafts", json=payload))
            self.assertEqual(sorted(r.status_code for r in results), [200, 201], [r.text for r in results])
            manual = results[0].json()
            self.assertIsNone(manual["comparison"])
            self.assertEqual(client.post("/drafts", json=dict(payload, title="other")).status_code, 409)
            feedback = dict(candidate_id="draft-a", rationale="Synthetic", improvements=["Shorten"], concerns=[],
                            scores=dict(grounding=7, audience_fit=7, hook=7, readability=7, actionability=7))
            candidate = dict(id="draft-a", post="Original", model="synthetic", provider="fixture",
                             review=feedback, overall_score=7)
            comparison = dict(post="Original", candidates=[candidate], selected_candidate_id="draft-a",
                              recommended_candidate_id="draft-a", warnings=[], judge_model="fixture", judge_status="reviewed")
            generated = dict(payload, create_key=str(uuid4()), generation_brief=brief, comparison=comparison)
            response = client.post("/drafts", json=generated)
            self.assertEqual(response.status_code, 201, response.text)
            item = response.json()
            path = "/drafts/" + item["id"]
            self.assertEqual(client.get(path).json()["comparison"], comparison)
            self.assertEqual(item["review_state"], "reviewed")
            page = client.get("/drafts", params=dict(q=key + "%_", limit=1)).json()
            self.assertTrue(page["has_more"])
            self.assertEqual(len(page["items"]), 1)
            second = client.get("/drafts", params=dict(q=key + "%_", limit=1, offset=1)).json()
            self.assertNotEqual(second["items"][0]["id"], page["items"][0]["id"])
            self.assertEqual(client.get("/drafts", params=dict(q=key + "__")).json()["items"], [])
            results = race(lambda i: client.patch(path, json=dict(expected_version=1, title="Rename " + str(i))))
            self.assertEqual(sorted(r.status_code for r in results), [200, 409])
            self.assertEqual(client.get(path).json()["latest_revision"]["number"], 1)
            result = client.patch(path, json=dict(expected_version=2, form=dict(brief, audience="Founders"))).json()
            self.assertEqual((result["version"], result["review_state"], result["current_review"]), (3, "stale", None))
            self.assertEqual(client.patch(path, json=dict(expected_version=3, editor_text="Original")).json()["version"], 3)
            result = client.patch(path, json=dict(expected_version=3, editor_text="Changed")).json()
            self.assertEqual(result["latest_revision"]["number"], 3)
            self.assertEqual(result["comparison"], comparison)
            snapshot = dict(reviewed_text="Changed", reviewed_brief=dict(brief, audience="Founders"),
                            judge_model="fixture", status="reviewed", feedback=dict(feedback, candidate_id="edited-draft"))
            result = client.patch(path, json=dict(expected_version=4, review=snapshot)).json()
            self.assertEqual(result["current_review"], snapshot)
            self.assertEqual(result["latest_revision"]["number"], 3)
            self.assertEqual(client.patch(path, json=dict(expected_version=5, review=snapshot)).json()["version"], 5)
            self.assertEqual(client.post("/drafts", json=generated).json()["version"], 5)
            self.assertEqual(client.patch("/drafts/" + manual["id"], json=dict(expected_version=1, selected_slot="draft-a")).status_code, 422)
            with patch("backend.services.drafts.repo.add_revision", side_effect=SQLAlchemyError("private")):
                failed = dict(generated, create_key=str(uuid4()))
                result = client.post("/drafts", json=failed)
                self.assertEqual(result.status_code, 503)
                self.assertIn("x-request-id", result.headers)
            self.assertEqual(client.delete(path, params=dict(expected_version=3)).status_code, 409)
            history = path + "/revisions"
            rows = client.get(history).json()["items"]
            self.assertEqual([r["number"] for r in rows], [3, 2, 1])
            first = history + "/" + rows[-1]["id"]
            self.assertEqual(client.get(first).json()["editor_text"], "Original")
            foreign = "/drafts/" + manual["id"] + "/revisions/" + rows[-1]["id"]
            self.assertEqual(client.get(foreign).status_code, 404)
            self.assertEqual(client.post(foreign + "/restore", json={"expected_version": 1}).status_code, 404)
            restore = first + "/restore"
            self.assertEqual(client.post(restore, json={"expected_version": 4}).status_code, 409)
            with patch("backend.services.drafts.repo.add_revision", side_effect=SQLAlchemyError("private")):
                self.assertEqual(client.post(restore, json={"expected_version": 5}).status_code, 503)
            self.assertEqual(client.get(path).json()["version"], 5)
            restored = client.post(restore, json={"expected_version": 5}).json()
            self.assertEqual(restored["current_review"]["feedback"], feedback)
            self.assertEqual(restored["comparison"], comparison)
            self.assertEqual(restored["latest_revision"]["origin"], "restore")
            self.assertEqual(client.post(restore, json={"expected_version": 6}).json()["version"], 6)
            self.assertEqual(client.get(history).json()["items"][1:], rows)
            self.assertEqual(client.delete(path, params=dict(expected_version=6)).status_code, 204)
            self.assertEqual(client.get(path).status_code, 404)
            self.assertEqual(client.delete("/drafts/" + manual["id"], params=dict(expected_version=1)).status_code, 204)
            with app.state.sessions() as session:
                self.assertIsNone(session.scalar(select(Draft.id).where(Draft.create_key == failed["create_key"])))
                for child in (DraftCandidate, DraftReview, DraftRevision):
                    self.assertEqual(session.scalar(select(func.count()).select_from(child).where(child.draft_id == item["id"])), 0)
            self.assertEqual(app.state.sessions.kw["bind"].pool.checkedout(), 0)
            for provider in providers:
                provider.assert_not_called()
