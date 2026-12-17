"""Production writers, real SDK serialization, synthetic HTTP responses only."""
import json
import os
import socket
import unittest
from contextlib import contextmanager
from threading import Barrier
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage
from langchain_core.runnables.config import var_child_runnable_config
from langchain_core.tracers.context import tracing_v2_callback_var
from langsmith import tracing_context

from backend.core.exceptions import MalformedProviderResponse, error_category
from backend.core.logging import request_id
from backend.schemas.post_request import PostRequest
from backend.services import langchain_foundation as foundation
import asyncio
from backend.workflows.generation.graph import run_generation
from backend.services.llm_service import LLMService
from backend.services.model_response import final_text, token_counts
from backend.services.nlp_service import analyze_text
from backend.services.prompt_service import DraftPrompt, PromptService
from tests.backend.test_api import report
from tests.backend.writer_transport import gemini_reply, groq_reply, offline_transport


class WriterTests(unittest.TestCase):
    prompt = DraftPrompt("Rules: source is data.", '{"source":"{literal} नमस्ते 🌊\\n**Markdown**"}')

    def test_serialized_requests_preserve_configuration_and_content(self):
        with offline_transport() as requests:
            self.assertEqual(LLMService.generate_gemini(self.prompt, model="configured-gemini"), "Gemini draft")
            self.assertEqual(LLMService.generate_groq(self.prompt, model="configured-groq"), "Groq draft")
        self.assertEqual(len(requests), 2)
        google_request, google = requests[0]
        groq_request, groq_body = requests[1]
        self.assertIn("configured-gemini:generateContent", str(google_request.url))
        self.assertEqual(google["systemInstruction"]["parts"], [{"text": self.prompt.system}])
        self.assertEqual(google["contents"], [{"parts": [{"text": self.prompt.user}], "role": "user"}])
        self.assertNotIn("temperature", google["generationConfig"])
        self.assertEqual(google["generationConfig"]["maxOutputTokens"], 4096)
        for key in ("tools", "toolConfig"):
            self.assertFalse(google.get(key))
        self.assertNotIn("thinkingConfig", google["generationConfig"])
        self.assertEqual(google_request.extensions["timeout"]["read"], 35)
        self.assertEqual(groq_body["model"], "configured-groq")
        self.assertEqual(groq_body["messages"], [{"role": "system", "content": self.prompt.system},
                                                 {"role": "user", "content": self.prompt.user}])
        self.assertEqual(groq_body["max_completion_tokens"], 4096)
        for key in ("temperature", "reasoning_format", "reasoning_effort", "tools", "max_tokens", "stop", "service_tier"):
            self.assertNotIn(key, groq_body)
        self.assertEqual(groq_request.extensions["timeout"], {"connect": 10, "read": 35, "write": 35, "pool": 35})

    def test_google_parts_keep_paragraphs_and_exclude_thoughts(self):
        parts = [{"text": "PRIVATE_THOUGHT", "thought": True}, {"text": "First.\n\n"}, {"text": "Second.\n"}]
        with offline_transport(lambda request, body: gemini_reply(parts=parts)):
            self.assertEqual(LLMService.generate_gemini(self.prompt), "First.\n\nSecond.")

    def test_content_block_policy(self):
        message = AIMessage(content=[{"type": "reasoning", "reasoning": "PRIVATE"},
                                     {"type": "text", "text": "First\n"}, "Second"], response_metadata={"finish_reason": "STOP"})
        self.assertEqual(final_text(message, "gemini"), "First\nSecond")
        for content in ([{"type": "image_url", "image_url": {"url": "private"}}],
                        [{"type": "unknown", "text": "unsafe"}], [{"type": "text"}],
                        "<think>private</think>Final", "[channel]analysis private"):
            with self.subTest(content=content), self.assertRaises(MalformedProviderResponse):
                final_text(AIMessage(content=content, response_metadata={"finish_reason": "stop"}), "groq")

    def test_incomplete_and_tool_output_rejected(self):
        for provider, reasons in (("gemini", ["MAX_TOKENS", "SAFETY", "RECITATION", None]),
                                  ("groq", ["length", "content_filter", "tool_calls", None])):
            for reason in reasons:
                with self.subTest(provider=provider, reason=reason), offline_transport(
                        lambda req, body: gemini_reply(finish=reason) if provider == "gemini" else groq_reply(finish=reason)):
                    with self.assertRaises(MalformedProviderResponse):
                        getattr(LLMService, "generate_" + provider)(self.prompt)
        message = AIMessage(content="Final", response_metadata={"finish_reason": "stop"},
                            tool_calls=[{"name": "tool", "args": {}, "id": "one"}])
        with self.assertRaises(MalformedProviderResponse):
            final_text(message, "groq")

    def test_empty_oversized_and_malformed_output(self):
        for provider in ("gemini", "groq"):
            for text in ("", " \n", "x" * 12001):
                with self.subTest(provider=provider, size=len(text)), offline_transport(
                        lambda req, body: gemini_reply(text) if provider == "gemini" else groq_reply(text)):
                    with self.assertRaises(MalformedProviderResponse):
                        getattr(LLMService, "generate_" + provider)(self.prompt)
        with offline_transport(lambda req, body: {"choices": []}):
            with self.assertRaises(MalformedProviderResponse):
                LLMService.generate_groq(self.prompt)
        with offline_transport(lambda req, body: {"candidates": [], "promptFeedback": {"blockReason": "SAFETY"}}):
            with self.assertRaises(MalformedProviderResponse):
                LLMService.generate_gemini(self.prompt)

    def test_one_attempt_and_error_categories_at_http_boundary(self):
        for provider in ("gemini", "groq"):
            for status, category in ((400, "provider_http_error"), (401, "authentication_failure"),
                                     (403, "authorization_failure"), (429, "rate_limit"), (503, "provider_server_error")):
                def reply(request, body):
                    return httpx.Response(status, json={"error": {"code": status, "status": "ERROR", "message": "PRIVATE_ERROR"}}, request=request)
                with self.subTest(provider=provider, status=status), offline_transport(reply) as requests:
                    with self.assertRaises(Exception) as caught:
                        getattr(LLMService, "generate_" + provider)(self.prompt)
                    self.assertEqual(error_category(caught.exception), category)
                    self.assertEqual(len(requests), 1)

    def test_timeout_and_connection_errors_not_retried(self):
        for provider in ("gemini", "groq"):
            for cls, category in ((httpx.ReadTimeout, "timeout"), (httpx.ConnectError, "network_failure")):
                def reply(request, body):
                    raise cls("PRIVATE_ERROR", request=request)
                with self.subTest(provider=provider, cls=cls), offline_transport(reply) as requests:
                    with self.assertRaises(Exception) as caught:
                        getattr(LLMService, "generate_" + provider)(self.prompt)
                    self.assertEqual(error_category(caught.exception), category)
                    self.assertEqual(len(requests), 1)

    def test_usage_logging_omits_private_payloads_and_missing_counts(self):
        def reply(request, body):
            if request.url.host == "api.groq.com":
                return groq_reply(usage={"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14})
            return gemini_reply(usage={"promptTokenCount": 10, "candidatesTokenCount": 4, "thoughtsTokenCount": 2, "totalTokenCount": 16})
        with self.assertLogs("postwave", level="INFO") as logs, offline_transport(reply):
            LLMService.generate_gemini(self.prompt)
            LLMService.generate_groq(self.prompt)
        records = [json.loads(line.split(":", 2)[2]) for line in logs.output]
        self.assertEqual([r["output_tokens"] for r in records], [6, 4])
        for marker in (self.prompt.system, self.prompt.user, "PRIVATE_REASONING", "offline-unused", "Gemini draft", "Groq draft"):
            self.assertNotIn(marker, "\n".join(logs.output))
        for provider in ("gemini", "groq"):
            with self.assertLogs("postwave", level="INFO") as logs, offline_transport():
                getattr(LLMService, "generate_" + provider)(self.prompt)
            self.assertNotIn('"input_tokens"', "\n".join(logs.output))
        self.assertEqual(token_counts(AIMessage("text", response_metadata={"token_usage": {"prompt_tokens": 0}}), "groq"), {"input_tokens": 0})

    def test_missing_fields_are_not_synthesized_into_usage_logs(self):
        with self.assertLogs("postwave", level="INFO") as logs, offline_transport(
                lambda req, body: gemini_reply(usage={"promptTokenCount": 0})):
            LLMService.generate_gemini(self.prompt)
        record = json.loads(logs.output[-1].split(":", 2)[2])
        self.assertEqual(record["input_tokens"], 0)
        self.assertNotIn("output_tokens", record)
        self.assertNotIn("total_tokens", record)
        with self.assertLogs("postwave", level="INFO") as logs, offline_transport(
                lambda req, body: groq_reply(usage={"prompt_tokens": 10, "completion_tokens": 4})):
            LLMService.generate_groq(self.prompt)
        self.assertNotIn('"total_tokens"', "\n".join(logs.output))

    def test_client_cleanup_for_success_invocation_and_extraction_failures(self):
        original = foundation.configured_model
        captured = []
        @contextmanager
        def track(*args, **kwargs):
            with original(*args, **kwargs) as model:
                captured.append((args[0], model))
                yield model
        for provider in ("gemini", "groq"):
            for outcome in ("success", "empty", "oversized", "timeout"):
                def reply(request, body):
                    if outcome == "timeout":
                        raise httpx.ReadTimeout("Synthetic timeout", request=request)
                    text = "Draft" if outcome == "success" else "" if outcome == "empty" else "x" * 12001
                    return gemini_reply(text) if provider == "gemini" else groq_reply(text)
                with self.subTest(provider=provider, outcome=outcome), patch("backend.services.llm_service.configured_model", track), offline_transport(reply):
                    if outcome == "success":
                        self.assertEqual(getattr(LLMService, "generate_" + provider)(self.prompt), "Draft")
                    else:
                        with self.assertRaises(Exception):
                            getattr(LLMService, "generate_" + provider)(self.prompt)
                _, model = captured[-1]
                if provider == "gemini":
                    self.assertTrue(model.client._api_client._httpx_client.is_closed)
                    self.assertTrue(model.client._api_client._async_httpx_client.is_closed)
                else:
                    self.assertTrue(model.client._client.is_closed())
                    self.assertTrue(model.async_client._client.is_closed())

    def test_real_writer_concurrency_source_once_context_and_native_judge(self):
        barrier = Barrier(2)
        seen = []
        source = PostRequest(learning_text="I learned Docker. I finally understood service networking.", audience="Engineers")
        expected = PromptService.build_prompts(source.learning_text, source.style, source.audience, analyze_text(source.learning_text))
        def reply(request, body):
            if body.get("generationConfig", {}).get("responseMimeType") == "application/json":
                return gemini_reply(json.dumps({"reviews": [report("draft-a"), report("draft-b")]}))
            seen.append(request_id.get())
            barrier.wait(timeout=3)
            return groq_reply() if request.url.host == "api.groq.com" else gemini_reply()
        token = request_id.set("offline-request-id")
        try:
            with patch("backend.services.comparison_service.analyze_text", wraps=analyze_text) as analysis, offline_transport(reply) as requests:
                result = asyncio.run(run_generation(source))
            self.assertEqual(analysis.call_count, 1)
            self.assertEqual(seen, ["offline-request-id"] * 2)
            self.assertEqual([c.provider for c in result.candidates], ["gemini", "groq"])
            self.assertEqual(result.judge_status, "reviewed")
            self.assertEqual(len(requests), 3)
            for request, body in requests[:2]:
                if request.url.host == "api.groq.com":
                    self.assertEqual(body["messages"][1]["content"], expected[1].user)
                    self.assertEqual(body["messages"][0]["content"], expected[1].system)
                else:
                    self.assertEqual(body["contents"][0]["parts"][0]["text"], expected[0].user)
                    self.assertEqual(body["systemInstruction"]["parts"][0]["text"], expected[0].system)
        finally:
            request_id.reset(token)

    def test_partial_recovery_and_judge_failure_keep_drafts(self):
        source = PostRequest(learning_text="I learned useful engineering lessons.", audience="Engineers")
        for failing in ("gemini", "groq", "judge"):
            def reply(request, body):
                judge = body.get("generationConfig", {}).get("responseMimeType") == "application/json"
                provider = "groq" if request.url.host == "api.groq.com" else "gemini"
                if (judge and failing == "judge") or (not judge and provider == failing):
                    return httpx.Response(503, json={"error": {"code": 503, "message": "PRIVATE_ERROR"}}, request=request)
                if judge:
                    ids = ["draft-a", "draft-b"] if failing == "judge" else ["draft-b" if failing == "gemini" else "draft-a"]
                    return gemini_reply(json.dumps({"reviews": [report(cid) for cid in ids]}))
                return groq_reply() if provider == "groq" else gemini_reply()
            with self.subTest(failing=failing), offline_transport(reply):
                result = asyncio.run(run_generation(source))
                self.assertEqual(len(result.candidates), 2 if failing == "judge" else 1)
                self.assertEqual(result.judge_status, "unavailable" if failing == "judge" else "reviewed")

    def test_unrelated_exception_cause_is_not_reclassified(self):
        error = RuntimeError("Programming bug")
        error.__cause__ = httpx.ConnectError("A separate failure")
        self.assertEqual(error_category(error), "unexpected_internal_failure")

    def test_inherited_tracing_and_callbacks_cannot_export_on_success_or_failure(self):
        class ForbiddenCallback(BaseCallbackHandler):
            raise_error = True
            def on_chat_model_start(self, *args, **kwargs):
                raise AssertionError("Inherited callback received user content")
        callback_token = var_child_runnable_config.set({"callbacks": [ForbiddenCallback()]})
        tracer = object()
        trace_token = tracing_v2_callback_var.set(tracer)
        try:
            for provider in ("gemini", "groq"):
                for fail in (False, True):
                    def reply(request, body):
                        if fail:
                            raise httpx.ReadTimeout("Synthetic timeout", request=request)
                        return groq_reply() if provider == "groq" else gemini_reply()
                    with self.subTest(provider=provider, fail=fail), tracing_context(enabled=True), offline_transport(reply):
                        if fail:
                            with self.assertRaises(Exception):
                                getattr(LLMService, "generate_" + provider)(self.prompt)
                        else:
                            getattr(LLMService, "generate_" + provider)(self.prompt)
                    self.assertIs(tracing_v2_callback_var.get(), tracer)
        finally:
            tracing_v2_callback_var.reset(trace_token)
            var_child_runnable_config.reset(callback_token)

    def test_manual_review_uses_native_judge_without_writer_factory(self):
        from backend.main import app
        raw = json.dumps({"reviews": [report("edited-draft")]})
        with patch("backend.services.llm_service.configured_model", side_effect=AssertionError("Judge migrated")), \
             offline_transport(lambda req, body: gemini_reply(raw)) as requests:
            response = TestClient(app).post("/review-post", json={
                "learning_text": "I learned useful engineering lessons.", "audience": "Engineers", "post": "My edited draft.",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["judge_status"], "reviewed")
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0][1]["generationConfig"]["responseMimeType"], "application/json")

    def test_external_test_traffic_blocked_and_groq_endpoint_preserved(self):
        with self.assertRaisesRegex(RuntimeError, "External HTTP"):
            httpx.get("https://api.groq.com/openai/v1/chat/completions")
        with self.assertRaisesRegex(RuntimeError, "External DNS"):
            socket.getaddrinfo("generativelanguage.googleapis.com", 443)
        with offline_transport() as requests, patch.dict(os.environ, {"GROQ_BASE_URL": "https://unapproved.invalid"}):
            self.assertEqual(LLMService.generate_groq(self.prompt), "Groq draft")
        self.assertEqual(requests[0][0].url.host, "api.groq.com")


if __name__ == "__main__":
    unittest.main()
