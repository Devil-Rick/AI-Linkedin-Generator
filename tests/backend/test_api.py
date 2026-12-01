import json
import os
import unittest
from unittest.mock import patch, MagicMock
from threading import Barrier
from fastapi.testclient import TestClient
from backend.main import app
from backend.schemas.post_request import PostRequest
from backend.schemas.score_response import Candidate, JudgeOutput
from backend.services.llm_service import ConfigurationError, LLMService
from backend.services.score_service import ScoreService

def report(cid, score=8):
    return {"candidate_id": cid, "scores": {
        "grounding": score, "audience_fit": score, "hook": score,
        "readability": score, "actionability": score},
        "rationale": "Clear and grounded.", "improvements": ["Add a concrete next step."],
        "concerns": []}

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = {"learning_text": "A useful lesson from building a small team.", "style": "Practical", "audience": "Founders"}

    def call(self, gemini="Gemini draft.", groq="Groq draft.", reviews=None):
        def gemini_call(prompt, **kwargs):
            if kwargs.get("schema"):
                if isinstance(reviews, Exception):
                    raise reviews
                return reviews if isinstance(reviews, str) else json.dumps({"reviews": reviews or [report("draft-a", 7), report("draft-b", 9)]})
            if isinstance(gemini, Exception):
                raise gemini
            return gemini
        with patch.object(LLMService, "generate_gemini", side_effect=gemini_call), patch.object(
            LLMService, "generate_groq", **({"side_effect": groq} if isinstance(groq, Exception) else {"return_value": groq})
        ):
            return self.client.post("/generate-post", json=self.payload)

    def test_health_without_credentials(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_judge_selects_best_and_exposes_both_drafts(self):
        response = self.call()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["post"], "Groq draft.")
        self.assertEqual(body["recommended_candidate_id"], "draft-b")
        self.assertEqual(body["judge_status"], "reviewed")
        self.assertEqual(len(body["candidates"]), 2)
        self.assertEqual(body["candidates"][1]["overall_score"], 9)
        self.assertEqual(body["candidates"][1]["review"]["improvements"], ["Add a concrete next step."])

    def test_weighted_score_and_tie_break(self):
        a, b = report("draft-a", 8), report("draft-b", 8)
        a["scores"]["grounding"] = 9
        a["scores"]["hook"] = 6
        body = self.call(reviews=[b, a]).json()
        self.assertEqual(body["recommended_candidate_id"], "draft-a")
        self.assertEqual(body["candidates"][0]["overall_score"], 8)
        self.assertEqual(self.call(reviews=[report("draft-b"), report("draft-a")]).json()["recommended_candidate_id"], "draft-a")

    def test_invalid_input_never_calls_provider(self):
        for changes in [{"learning_text": " "}, {"learning_text": "a"*5001}, {"style": "Unknown"}, {"audience": " "}, {"audience": "a"*121}, {"extra": True}]:
            with self.subTest(changes=changes), patch.object(LLMService, "generate_gemini") as gemini, patch.object(LLMService, "generate_groq") as groq:
                self.assertEqual(self.client.post("/generate-post", json={**self.payload, **changes}).status_code, 422)
                gemini.assert_not_called()
                groq.assert_not_called()

    def test_missing_configuration(self):
        self.assertEqual(self.call(ConfigurationError(), ConfigurationError()).status_code, 503)

    def test_all_providers_fail_safely(self):
        response = self.call(RuntimeError("secret-provider-detail"), RuntimeError("secret"))
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("secret", response.text)

    def test_partial_failure_preserves_remaining_reviewed_draft(self):
        body = self.call(groq=RuntimeError("private error"), reviews=[report("draft-a")]).json()
        self.assertEqual(body["judge_status"], "reviewed")
        self.assertEqual(len(body["candidates"]), 1)
        self.assertTrue(any("Only one" in x for x in body["warnings"]))
        self.assertNotIn("private error", json.dumps(body))

    def test_gemini_unavailable_groq_is_unranked(self):
        body = self.call(gemini=ConfigurationError(), reviews=ConfigurationError()).json()
        self.assertEqual(body["post"], "Groq draft.")
        self.assertEqual(body["judge_status"], "unavailable")
        self.assertIsNone(body["recommended_candidate_id"])

    def test_malformed_judge_never_claims_a_winner(self):
        invalid = [
            "not json", '{"reviews":[]}',
            json.dumps({"reviews": [report("draft-a"), report("draft-a")]}),
            json.dumps({"reviews": [report("unknown"), report("draft-b")]}),
            json.dumps({"reviews": [report("draft-a", 11), report("draft-b")]}),
            json.dumps({"reviews": [report("draft-a", True), report("draft-b")]}),
            json.dumps({"reviews": [report("draft-a")]}),
            RuntimeError("secret judge error"),
        ]
        for value in invalid:
            with self.subTest(value=value):
                body = self.call(reviews=value).json()
                self.assertEqual(body["judge_status"], "unavailable")
                self.assertIsNone(body["recommended_candidate_id"])
                self.assertTrue(all(c["review"] is None and c["overall_score"] is None for c in body["candidates"]))
                self.assertNotIn("secret judge error", json.dumps(body))

    def test_review_edited_post(self):
        with patch.object(LLMService, "generate_gemini", return_value=json.dumps({"reviews": [report("edited-draft")]})) as judge, patch.object(LLMService, "generate_groq") as groq:
            response = self.client.post("/review-post", json={**self.payload, "post": " My edit. "})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["post"], "My edit.")
            self.assertEqual(response.json()["judge_status"], "reviewed")
            self.assertIn("My edit.", judge.call_args.args[0])
            groq.assert_not_called()

    def test_invalid_review_post(self):
        for post in [" ", "x"*12001]:
            with patch.object(LLMService, "generate_gemini") as judge:
                self.assertEqual(self.client.post("/review-post", json={**self.payload, "post": post}).status_code, 422)
                judge.assert_not_called()

    def test_judge_receives_source_without_provider_labels(self):
        source = PostRequest(**self.payload)
        candidates = [Candidate(id="draft-a", provider="hidden-provider", model="hidden-model", post="Candidate text.")]
        with patch.object(LLMService, "generate_gemini", return_value=json.dumps({"reviews": [report("draft-a")]})) as judge:
            ScoreService.review(source, candidates, model="judge-model")
            prompt = judge.call_args.args[0]
            self.assertIn(source.learning_text, prompt)
            self.assertIn(source.audience, prompt)
            self.assertNotIn("hidden-provider", prompt)
            self.assertNotIn("hidden-model", prompt)
            self.assertEqual(judge.call_args.kwargs["model"], "judge-model")

    def test_missing_keys(self):
        with patch.dict(os.environ, {}, clear=True):
            for fn in [LLMService.generate_gemini, LLMService.generate_groq]:
                with self.assertRaises(ConfigurationError):
                    fn("test")

    def test_empty_generation_is_not_selected(self):
        body = self.call(groq="", reviews=[report("draft-a")]).json()
        self.assertEqual(len(body["candidates"]), 1)

    def test_generation_runs_concurrently(self):
        barrier = Barrier(2)
        def generate(prompt, **kwargs):
            barrier.wait(timeout=2)
            return "A draft."
        with patch.object(LLMService, "generate_gemini", side_effect=generate), patch.object(LLMService, "generate_groq", side_effect=generate), patch.object(ScoreService, "review", return_value=JudgeOutput(reviews=[report("draft-a"), report("draft-b")])):
            self.assertEqual(self.client.post("/generate-post", json=self.payload).json()["judge_status"], "reviewed")

    def test_gemini_adapter_schema_and_incomplete_response(self):
        from google.genai import types
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch("google.genai.Client") as factory:
            response = factory.return_value.__enter__.return_value.models.generate_content.return_value
            response.text = json.dumps({"reviews": [report("draft-a")]})
            response.candidates = [MagicMock(finish_reason=types.FinishReason.STOP)]
            self.assertEqual(LLMService.generate_gemini("prompt", model="test-judge", schema=JudgeOutput.model_json_schema()), response.text)
            call = factory.return_value.__enter__.return_value.models.generate_content.call_args
            self.assertEqual(call.kwargs["model"], "test-judge")
            self.assertEqual(call.kwargs["config"].response_mime_type, "application/json")
            self.assertEqual(factory.call_args.kwargs["http_options"].retry_options.attempts, 1)
            response.candidates[0].finish_reason = types.FinishReason.MAX_TOKENS
            with self.assertRaises(ValueError):
                LLMService.generate_gemini("prompt")

    def test_groq_adapter_contract_and_empty_output(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), patch("httpx.Client") as factory:
            response = factory.return_value.__enter__.return_value.post.return_value
            response.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": " draft "}}]}
            self.assertEqual(LLMService.generate_groq("prompt", model="test-model"), "draft")
            call = factory.return_value.__enter__.return_value.post.call_args
            self.assertEqual(call.kwargs["json"]["model"], "test-model")
            self.assertEqual(call.kwargs["json"]["messages"][0]["content"], "prompt")
            for text in ["", None, "x"*12001]:
                response.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": text}}]}
                with self.assertRaises(ValueError):
                    LLMService.generate_groq("prompt")
            response.json.return_value = {"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]}
            with self.assertRaises(ValueError):
                LLMService.generate_groq("prompt")

if __name__ == "__main__":
    unittest.main()
