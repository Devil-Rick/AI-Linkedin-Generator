import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
import json
import logging
from threading import Barrier
import unittest
from unittest.mock import patch
from uuid import UUID

import httpx
from fastapi.testclient import TestClient
from google.genai.errors import ClientError, ServerError
from pydantic import ValidationError
from backend.main import app
from backend.core.config import ConfigurationError
from backend.core.exceptions import error_category, MalformedProviderResponse, InvalidStructuredOutput
from backend.core.logging import RequestContextMiddleware, configure_logging, logger, operation, request_id
from backend.services.llm_service import LLMService
from backend.services.score_service import ScoreService
from backend.services.comparison_service import generate_candidate
from backend.schemas.score_response import JudgeOutput
from tests.backend.test_api import report


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = dict(learning_text="PRIVATE_SOURCE_123456", audience="Developers", style="Practical")

    def test_unique_headers_ignore_client_ids(self):
        with self.assertLogs("postwave", level="INFO") as logs:
            first = self.client.get("/", headers={"X-Request-ID": "PRIVATE_CLIENT_ID"})
            second = self.client.post("/generate-post", json={})
        ids = [first.headers["X-Request-ID"], second.headers["X-Request-ID"]]
        self.assertNotEqual(*ids)
        for value in ids:
            self.assertEqual(UUID(value).version, 4)
        self.assertNotIn("PRIVATE_CLIENT_ID", " ".join(logs.output))
        self.assertIsNone(request_id.get())
        self.assertEqual(second.status_code, 422)

    def test_concurrent_requests_and_worker_contexts(self):
        barrier = Barrier(4)
        seen = []
        def writer(prompt, **kwargs):
            seen.append(request_id.get())
            barrier.wait(timeout=5)
            return "PRIVATE_GENERATED_DRAFT"
        judge_ids = []
        def judge(*args, **kwargs):
            judge_ids.append(request_id.get())
            return JudgeOutput(reviews=[report("draft-a"), report("draft-b")])
        with self.assertLogs("postwave", level="INFO") as logs, patch.object(LLMService, "generate_gemini", side_effect=writer), patch.object(LLMService, "generate_groq", side_effect=writer), patch.object(ScoreService, "review", side_effect=judge):
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(self.client.post, "/generate-post", json=self.payload) for _ in range(2)]
                responses = [future.result() for future in futures]
        ids = {response.headers["X-Request-ID"] for response in responses}
        self.assertEqual(len(ids), 2)
        for value in ids:
            self.assertEqual(seen.count(value), 2)
            self.assertEqual(judge_ids.count(value), 1)
        events = [json.loads(record.getMessage()) for record in logs.records]
        self.assertTrue(all(event["request_id"] in ids for event in events))
        self.assertNotIn("PRIVATE_GENERATED_DRAFT", str(events))
        self.assertIsNone(request_id.get())

    def test_cleanup_and_sanitized_unexpected_failure(self):
        async def fail(scope, receive, send):
            raise RuntimeError("PRIVATE_EXCEPTION_SECRET")
        async def run():
            sent = []
            async def send(message):
                sent.append(message)
            middleware = RequestContextMiddleware(fail)
            await middleware({"type": "http"}, None, send)
            self.assertIsNone(request_id.get())
            self.assertEqual(sent[0]["status"], 500)
            self.assertIn(b"x-request-id", dict(sent[0]["headers"]))
            self.assertEqual(sent[1]["body"], b"Internal Server Error")
        with self.assertLogs("postwave", level="INFO") as logs:
            asyncio.run(run())
        self.assertNotIn("PRIVATE_EXCEPTION_SECRET", str(logs.output))

    def test_cleanup_on_cancellation(self):
        async def fail(scope, receive, send):
            raise asyncio.CancelledError()
        async def run():
            with self.assertRaises(asyncio.CancelledError):
                await RequestContextMiddleware(fail)({"type": "http"}, None, None)
            self.assertIsNone(request_id.get())
        with self.assertLogs("postwave", level="INFO"):
            asyncio.run(run())

    def test_error_categories_use_types_and_codes(self):
        for code, expected in [(401,"authentication_failure"),(403,"authorization_failure"),(429,"rate_limit"),(503,"provider_server_error"),(400,"provider_http_error")]:
            response = httpx.Response(code, request=httpx.Request("POST", "https://example.invalid"))
            for error in [httpx.HTTPStatusError("SECRET",request=response.request,response=response), ClientError(code,{"error":{"message":"SECRET"}})]:
                self.assertEqual(error_category(error), expected)
        for error, expected in [(ServerError(500,{}),"provider_server_error"),(ConfigurationError("SECRET"),"missing_configuration"),(httpx.ReadTimeout("SECRET"),"timeout"),(httpx.ConnectError("SECRET"),"network_failure"),(MalformedProviderResponse("SECRET"),"malformed_provider_response"),(InvalidStructuredOutput("SECRET"),"invalid_structured_output"),(RuntimeError("401 timeout SECRET"),"unexpected_internal_failure")]:
            self.assertEqual(error_category(error), expected)
        try:
            JudgeOutput.model_validate({})
        except ValidationError as error:
            self.assertEqual(error_category(error), "invalid_structured_output")

    def test_monotonic_duration(self):
        with self.assertLogs("postwave", level="INFO") as logs, patch("backend.core.logging.perf_counter", side_effect=[10,10.25]):
            with operation("provider_generation", "gemini", "model"):
                pass
        completed = json.loads(logs.records[-1].getMessage())
        self.assertEqual(completed["duration_ms"], 250)

    def test_private_failures_and_fallback_are_safe(self):
        markers = ["FAKE_API_KEY", "PRIVATE_SOURCE_123456", "PRIVATE_PROMPT", "PRIVATE_POST", "RAW_JUDGE", "RAW_PROVIDER_BODY", "Bearer PRIVATE_AUTH"]
        response = httpx.Response(429, text=" ".join(markers), request=httpx.Request("POST", "https://example.invalid", headers={"Authorization":markers[-1]}))
        error = httpx.HTTPStatusError(" ".join(markers), request=response.request,response=response)
        with self.assertLogs("postwave", level="INFO") as logs, patch.object(LLMService,"generate_gemini",side_effect=error), patch.object(LLMService,"generate_groq",return_value="PRIVATE_POST"), patch.object(ScoreService,"review",side_effect=InvalidStructuredOutput(" ".join(markers))):
            result = self.client.post("/generate-post",json=self.payload)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()["judge_status"],"unavailable")
        self.assertEqual(len(result.json()["candidates"]),1)
        for marker in markers:
            self.assertNotIn(marker,str(logs.output))
        events = [json.loads(record.getMessage()) for record in logs.records]
        self.assertIn("partial_generation_recovered", [event["event"] for event in events])
        self.assertIn("rate_limit", [event.get("error_category") for event in events])
        for event in events:
            if event["event"].endswith(("_completed","_failed")) and event["event"] != "request_failed":
                self.assertGreaterEqual(event["duration_ms"],0)

    def test_handlers_are_idempotent(self):
        before = list(logger.handlers)
        configure_logging()
        configure_logging()
        self.assertEqual(logger.handlers,before)
        self.assertFalse(logger.propagate)

    def test_model_configuration_is_not_logged_raw(self):
        with self.assertLogs("postwave", level="INFO") as logs:
            with operation("judge_evaluation","gemini","PRIVATE_MODEL_CONFIG\nINJECTED"):
                pass
        self.assertNotIn("PRIVATE_MODEL_CONFIG",str(logs.output))
        self.assertNotIn("INJECTED",str(logs.output))

    def test_worker_context_restored_after_failure(self):
        def fail(*args, **kwargs):
            self.assertEqual(request_id.get(), "parent-test-id")
            raise httpx.ReadTimeout("PRIVATE_TIMEOUT")
        token = request_id.set("parent-test-id")
        try:
            with self.assertLogs("postwave", level="INFO"), ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(copy_context().run, generate_candidate, fail, "private", "model", "groq")
                with self.assertRaises(httpx.ReadTimeout):
                    future.result()
                self.assertIsNone(pool.submit(request_id.get).result())
        finally:
            request_id.reset(token)

    def test_missing_configuration_response_keeps_header(self):
        with self.assertLogs("postwave", level="INFO"), patch.object(LLMService,"generate_gemini",side_effect=ConfigurationError("fake")), patch.object(LLMService,"generate_groq",side_effect=ConfigurationError("fake")):
            response = self.client.post("/generate-post", json=self.payload)
        self.assertEqual(response.status_code,503)
        self.assertEqual(UUID(response.headers["X-Request-ID"]).version,4)
        self.assertIsNone(request_id.get())

    def test_malformed_groq_shape_has_safe_category(self):
        import os
        with patch.dict(os.environ,{"GROQ_API_KEY":"fake"}), patch("httpx.Client") as factory:
            factory.return_value.__enter__.return_value.post.return_value.json.return_value = {"choices":[]}
            with self.assertRaises(MalformedProviderResponse) as caught:
                LLMService.generate_groq("PRIVATE_PROMPT")
        self.assertEqual(error_category(caught.exception),"malformed_provider_response")
