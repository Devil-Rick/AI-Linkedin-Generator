import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.services.llm_service import ConfigurationError, LLMService

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = {"learning_text": "A useful lesson from building a small team.", "style": "Practical", "audience": "Founders"}

    def test_health_without_credentials(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    @patch.object(LLMService, "generate_gemini", return_value="A useful draft.")
    def test_contract(self, generate):
        response = self.client.post("/generate-post", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"post": "A useful draft."})
        self.assertIn(self.payload["learning_text"], generate.call_args.args[0])

    def test_invalid_input_never_calls_provider(self):
        for changes in [{"learning_text": " "}, {"learning_text": "a"*5001}, {"style": "Unknown"}, {"audience": " "}, {"audience": "a"*121}, {"extra": True}]:
            with self.subTest(changes=changes), patch.object(LLMService, "generate_gemini") as generate:
                self.assertEqual(self.client.post("/generate-post", json={**self.payload, **changes}).status_code, 422)
                generate.assert_not_called()

    @patch.object(LLMService, "generate_gemini", side_effect=ConfigurationError())
    def test_missing_configuration(self, generate):
        self.assertEqual(self.client.post("/generate-post", json=self.payload).status_code, 503)

    @patch.object(LLMService, "generate_gemini", side_effect=RuntimeError("secret-provider-detail"))
    def test_provider_error_is_sanitized(self, generate):
        response = self.client.post("/generate-post", json=self.payload)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("secret-provider-detail", response.text)

    def test_missing_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ConfigurationError):
                LLMService.generate_gemini("test")

if __name__ == "__main__":
    unittest.main()
