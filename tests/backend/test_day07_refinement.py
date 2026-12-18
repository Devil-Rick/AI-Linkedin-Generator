import json
import unittest
from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import patch

import httpx

from backend.core.logging import request_id
from backend.schemas.post_request import PostRequest
from backend.schemas.writing_intelligence import EvidenceIntegrityError
from backend.services.langchain_foundation import configured_model
from backend.services.score_service import ScoreService
from backend.workflows.refinement import RefinementRequest, run_refinement
from tests.backend.writer_transport import gemini_reply, groq_reply, offline_transport


class RefinementTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.request = RefinementRequest(PostRequest(learning_text="I traced a Docker timeout.", audience="Engineers"),
                                         "My edited account of the timeout.", "draft-b", "Improve clarity")

    async def test_real_transports_and_acceptance(self):
        editor = self.request.editor
        preview = "I traced 42 timeouts."
        for provider, response, expected in (
            ("groq", groq_reply(preview), "preview_available"),
            ("gemini", gemini_reply(editor), "no_change"),
            ("groq", groq_reply(finish="length"), "invalid_output"),
            ("gemini", None, "provider_failure"),
        ):
            closed = []

            @contextmanager
            def tracked(name, **kwargs):
                try:
                    with configured_model(name, **kwargs) as model:
                        yield model
                finally:
                    if name == "gemini":
                        closed.append(model.client._api_client._httpx_client.is_closed
                                      and model.client._api_client._async_httpx_client.is_closed)
                    else:
                        closed.append(model.client._client.is_closed() and model.async_client._client.is_closed())

            def reply(request, body):
                self.assertEqual(request_id.get(), "refine-offline")
                self.assertEqual(request.url.host == "api.groq.com", provider == "groq")
                if provider == "groq":
                    system, human = body["messages"]
                    self.assertEqual((system["role"], human["role"]), ("system", "user"))
                    self.assertIn("Clarify ambiguous references", system["content"])
                    self.assertEqual(json.loads(human["content"])["editor"], editor)
                if response is None:
                    raise httpx.ReadTimeout("offline", request=request)
                return response

            snapshot = replace(self.request, candidate_id="draft-a" if provider == "gemini" else "draft-b")
            token = request_id.set("refine-offline")
            try:
                with self.subTest(expected=expected), offline_transport(reply) as calls, patch(
                    "backend.services.llm_service.configured_model", tracked
                ), patch.object(ScoreService, "review", side_effect=AssertionError) as judge:
                    result = await run_refinement(snapshot)
                    self.assertEqual(result.status, expected)
                    self.assertEqual(len(calls), 1)
                    judge.assert_not_called()
                    self.assertEqual(closed, [True])
                    self.assertEqual(snapshot.editor, editor)
                    if expected == "preview_available":
                        self.assertEqual(result.preview, preview)
                        span = result.warnings[0].draft_evidence[0]
                        self.assertEqual(preview[span.start:span.end], "42")
                    else:
                        self.assertIsNone(result.preview)
            finally:
                request_id.reset(token)

    async def test_analysis_fallback_and_routing(self):
        def reply(request, body):
            payload = json.loads(body["messages"][1]["content"])
            self.assertEqual(payload["source"], self.request.brief.learning_text)
            self.assertNotIn("context", payload)
            self.assertNotIn("observations", payload)
            return groq_reply("I traced the timeout.")

        with offline_transport(reply) as calls:
            with patch("backend.workflows.refinement.analyze_text", side_effect=EvidenceIntegrityError):
                self.assertEqual((await run_refinement(self.request)).status, "preview_available")
            with patch("backend.workflows.refinement.analyze_text", side_effect=RuntimeError):
                with self.assertRaises(RuntimeError):
                    await run_refinement(self.request)
            self.assertEqual((await run_refinement(replace(self.request, intention="unknown"))).status,
                             "invalid_request")
            self.assertEqual(len(calls), 1)
