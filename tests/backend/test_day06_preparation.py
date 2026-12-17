import json
import unittest
from unittest.mock import patch

from backend.core.logging import request_id
from backend.examples.day06_preparation import preparation_demo
from backend.schemas.post_request import PostRequest
from backend.schemas.score_response import Candidate
from backend.schemas.writing_intelligence import EvidenceIntegrityError
from backend.services.nlp_service import analyze_text
from backend.services.prompt_service import PromptService
from backend.workflows.generation.nodes import prepare
from backend.workflows.generation.state import merge_outcomes


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.request = PostRequest(learning_text="I felt nervous before the release. My teammate was relieved after the rollback.", audience="Engineers")

    def test_one_analysis_preserves_service_prompts_and_context(self):
        request = self.request
        expected = PromptService.build_prompts(request.learning_text, request.style, request.audience,
                                               analyze_text(request.learning_text))

        def correlated_analysis(source):
            self.assertEqual(request_id.get(), "batch2-fixture")
            return analyze_text(source)

        token = request_id.set("batch2-fixture")
        try:
            with patch("backend.services.comparison_service.analyze_text", side_effect=correlated_analysis) as analysis:
                result = preparation_demo().invoke({"request": request})
        finally:
            request_id.reset(token)
        analysis.assert_called_once_with(request.learning_text)
        self.assertEqual((result["gemini_prompt"], result["groq_prompt"]), expected)
        self.assertNotIn("response", result)

    def test_known_defect_falls_back_and_unexpected_error_escapes(self):
        with patch("backend.services.comparison_service.analyze_text", side_effect=EvidenceIntegrityError("fixture")):
            prompts = prepare({"request": self.request})
        for prompt in prompts.values():
            payload = json.loads(prompt.user)
            self.assertEqual(payload["source"], self.request.learning_text)
            self.assertNotIn("context", payload)
        with patch("backend.services.comparison_service.analyze_text", side_effect=RuntimeError("fixture")):
            with self.assertRaises(RuntimeError):
                prepare({"request": self.request})

    def test_merge_orders_disjoint_updates_and_rejects_invalid_updates(self):
        candidate = Candidate(id="draft-a", provider="gemini", model="fixture", post="Fixture draft.")
        first = {"draft-a": candidate}
        second = {"draft-b": "configuration"}
        self.assertEqual(list(merge_outcomes(second, first)), ["draft-a", "draft-b"])
        self.assertEqual(merge_outcomes(first, second), merge_outcomes(second, first))
        self.assertEqual(list(second), ["draft-b"])
        for update in (first, {"draft-b": candidate}, {"draft-b": "private error"}, {"unknown": "generation"}):
            with self.assertRaises(ValueError):
                merge_outcomes(first, update)
