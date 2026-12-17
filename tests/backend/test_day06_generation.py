"""Exercise the production graph through FastAPI using synthetic SDK HTTP."""
from fastapi.testclient import TestClient
import json
import unittest
from unittest.mock import patch

import httpx

from backend.schemas.post_request import PostRequest
from backend.main import app
from backend.schemas.score_response import ComparisonResponse
from backend.services.llm_service import ConfigurationError
from backend.workflows.generation.graph import generation_graph
from tests.backend.test_api import report
from tests.backend.writer_transport import gemini_reply, groq_reply, offline_transport


class GenerationParityTests(unittest.TestCase):
    def test_responses_and_call_budgets(self):
        source = PostRequest(learning_text="We reviewed the release checklist together.", audience="Engineers")
        for failures, judge in [
            ((), "tie"), ((), "winner"), (("groq",), "valid"), (("gemini",), "valid"),
            ((), "timeout"), ((), "invalid_id"), (("groq",), "malformed"),
            (("groq", "gemini"), "skip"),
        ]:
            ids = [cid for cid, provider in (("draft-a", "gemini"), ("draft-b", "groq")) if provider not in failures]
            def reply(request, body):
                if body.get("generationConfig", {}).get("responseMimeType") == "application/json":
                    payload = json.loads(body["contents"][0]["parts"][0]["text"].split("Payload:\n")[-1])
                    self.assertEqual([c["candidate_id"] for c in payload["candidates"]], ids)
                    self.assertTrue(all(set(c) == {"candidate_id", "post"} for c in payload["candidates"]))
                    if judge == "timeout":
                        raise httpx.ReadTimeout("fixture", request=request)
                    if judge == "malformed":
                        return gemini_reply("invalid json")
                    reviews = [report(cid, 9 if judge == "winner" and cid == "draft-b" else 8)
                               for cid in reversed(ids)]
                    if judge == "invalid_id":
                        reviews[0]["candidate_id"] = "unknown"
                    return gemini_reply(json.dumps({"reviews": reviews}))
                provider = "groq" if request.url.host == "api.groq.com" else "gemini"
                if provider in failures:
                    raise httpx.ReadTimeout("fixture", request=request)
                return groq_reply() if provider == "groq" else gemini_reply()

            with self.subTest(failures=failures, judge=judge):
                with offline_transport(reply) as calls, patch.object(generation_graph, "ainvoke", wraps=generation_graph.ainvoke) as invoke:
                    response = TestClient(app).post("/generate-post", json=source.model_dump())
                    invoke.assert_awaited_once()
                    self.assertEqual(len(calls), 2 + bool(ids))
                if ids:
                    self.assertEqual(response.status_code, 200)
                    actual = ComparisonResponse.model_validate(response.json())
                    self.assertEqual([c.id for c in actual.candidates], ids)
                    if judge in ("timeout", "invalid_id", "malformed"):
                        self.assertIsNone(actual.recommended_candidate_id)
                        self.assertTrue(all(c.overall_score is None and c.review is None for c in actual.candidates))
                    else:
                        self.assertEqual(actual.recommended_candidate_id, "draft-b" if judge == "winner" else ids[0])

                else:
                    self.assertEqual(response.status_code, 502)

    def test_both_credentials_missing(self):
        source = PostRequest(learning_text="We reviewed the release checklist together.", audience="Engineers")
        with offline_transport() as calls, patch("backend.core.config.api_key", side_effect=ConfigurationError("fixture")):
            response = TestClient(app).post("/generate-post", json=source.model_dump())
            self.assertEqual(response.status_code, 503)
            self.assertEqual(calls, [])
