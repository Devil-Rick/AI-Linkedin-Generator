import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app
from backend.core.exceptions import InvalidStructuredOutput
from backend.services.nlp_service import analyze_text
from backend.services.llm_service import LLMService
from backend.schemas.writing_intelligence import EvidenceIntegrityError


class DynamicPromptTests(unittest.TestCase):
    def exercise(self, source, *, fallback=False):
        calls = {}
        def gemini(prompt, **kwargs):
            if kwargs.get("schema"):
                calls["judge"] = prompt
                raise InvalidStructuredOutput("offline judge")
            calls["a"] = prompt
            return "First controlled draft."
        def groq(prompt, **kwargs):
            calls["b"] = prompt
            return "Second controlled draft."
        with patch("backend.services.comparison_service.analyze_text",
                   side_effect=EvidenceIntegrityError("private") if fallback else analyze_text) as analyzer, \
             patch.object(LLMService, "generate_gemini", side_effect=gemini), \
             patch.object(LLMService, "generate_groq", side_effect=groq):
            client = TestClient(app)
            client.post("/generate-post", json={"learning_text":"short","audience":"Engineers"})
            analyzer.assert_not_called()
            response = client.post("/generate-post", json={"learning_text": source,"audience":"Engineers"})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.headers.get("x-request-id"))
            analyzer.assert_called_once_with(source)
        self.assertIn(source, calls["judge"])
        for side in ("a","b"):
            self.assertEqual(json.loads(calls[side].user)["source"],source)
        return calls

    def test_alternative(self):
        calls = self.exercise("After implementing concurrent LLM requests, I finally understood why asynchronous execution matters.")
        a,b = [json.loads(calls[key].user) for key in ("a","b")]
        self.assertEqual(a.pop("optional_angle"),"The stated learning or discovery")
        self.assertEqual(b.pop("optional_angle"),"The technical observation and its practical significance")
        self.assertEqual(a,b)
        self.assertNotIn("tokens",a["context"])

    def test_fallback_and_sparse(self):
        for fail in [False, True]:
            calls = self.exercise("Docker........", fallback=fail)
            self.assertEqual(calls["a"],calls["b"])
            self.assertNotIn("context", json.loads(calls["a"].user))
