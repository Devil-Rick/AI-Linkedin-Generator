"""Offline foundation contracts; no production transport migration."""
import asyncio
import json
import os
import socket
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tracers.context import tracing_v2_callback_var
from langchain_core.prompts import ChatPromptTemplate
from langsmith import tracing_context
from langsmith.utils import tracing_is_enabled

from backend.core.config import ConfigurationError
from backend.services.langchain_foundation import configured_model, local_execution, to_messages
from backend.services.prompt_service import DraftPrompt


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.resources = ExitStack()
        self.addCleanup(self.resources.close)
        self.resources.enter_context(patch.dict(os.environ, {
            "GEMINI_API_KEY": "offline-unused", "GROQ_API_KEY": "offline-unused",
            "GEMINI_MODEL": "gemini-2.5-flash", "GROQ_MODEL": "openai/gpt-oss-120b",
            "LANGSMITH_TRACING": "true", "LANGCHAIN_TRACING_V2": "true",
            "LANGCHAIN_TRACING": "false", "LANGCHAIN_HANDLER": "false",
            "LANGSMITH_API_KEY": "offline-unused",
        }))
        # Detect attempted networking, including construction and teardown.
        for target in ("socket.socket.connect", "socket.create_connection",
                       "httpx.Client.send", "httpx.AsyncClient.send"):
            self.resources.enter_context(patch(target, side_effect=AssertionError("Network forbidden")))

    def test_message_roles_and_exact_source(self):
        source = 'Unicode नमस्ते 🌊\n```python\nprint({"x": "{audience}"})\n```\n**Quoted** "stay"'
        prompt = DraftPrompt("System\n{unchanged}", json.dumps({"source": source}, ensure_ascii=False))
        messages = to_messages(prompt)
        self.assertIsInstance(messages[0], SystemMessage)
        self.assertIsInstance(messages[1], HumanMessage)
        self.assertEqual([m.content for m in messages], [prompt.system, prompt.user])
        self.assertEqual(json.loads(messages[1].content)["source"], source)

    def test_template_values_are_not_reinterpreted(self):
        template = ChatPromptTemplate.from_messages([("system", "For {audience}"), ("human", "{source}")])
        source = '{"literal": "{audience}"}\nनमस्ते 🌊'
        with local_execution():
            messages = template.invoke({"audience": "engineers", "source": source}).to_messages()
        self.assertEqual(messages[0].content, "For engineers")
        self.assertEqual(messages[1].content, source)

    def test_gemini_prepared_request_and_cleanup(self):
        with configured_model("gemini") as model:
            client = model.client
            self.assertFalse(tracing_is_enabled())
            request = model._prepare_request(to_messages(DraftPrompt("Instructions", "Exact {source}")))
            self.assertEqual(request["model"], "gemini-2.5-flash")
            config = request["config"]
            self.assertIsNone(config.temperature)
            self.assertEqual(config.max_output_tokens, 4096)
            self.assertEqual(config.http_options.timeout, 35000)
            self.assertEqual(config.http_options.retry_options.attempts, 1)
            self.assertEqual(config.system_instruction.parts[0].text, "Instructions")
            self.assertEqual(request["contents"][0].parts[0].text, "Exact {source}")
            sync = client._api_client._httpx_client
            asynchronous = client._api_client._async_httpx_client
        self.assertTrue(sync.is_closed)
        self.assertTrue(asynchronous.is_closed)

    def test_groq_prepared_request_and_cleanup(self):
        with configured_model("groq") as model:
            self.assertFalse(tracing_is_enabled())
            messages, params = model._create_message_dicts(to_messages(DraftPrompt("Rules", "Brief")), None)
            self.assertEqual(messages, [{"role": "system", "content": "Rules"}, {"role": "user", "content": "Brief"}])
            self.assertEqual(params["model"], "openai/gpt-oss-120b")
            self.assertNotIn("temperature", params)
            self.assertNotIn("max_tokens", params)
            self.assertEqual(params["max_completion_tokens"], 4096)
            sync, asynchronous = model.client._client, model.async_client._client
            self.assertEqual(sync.max_retries, 0)
            self.assertEqual(asynchronous.max_retries, 0)
            self.assertIsInstance(sync.timeout, httpx.Timeout)
            self.assertEqual(sync.timeout.connect, 10)
            self.assertEqual(sync.timeout.read, 35)
            self.assertEqual(sync.timeout.write, 35)
            self.assertEqual(sync.timeout.pool, 35)
        self.assertTrue(sync.is_closed())
        self.assertTrue(asynchronous.is_closed())

    def test_missing_credentials_fail_before_clients(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "Gemini_API_Key": "", "GROQ_API_KEY": ""}):
            for provider in ("gemini", "groq"):
                with self.subTest(provider=provider), self.assertRaises(ConfigurationError):
                    with configured_model(provider):
                        self.fail("Missing credentials accepted")

    def test_legacy_key_and_environment_models(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "Gemini_API_Key": "legacy-offline",
                                     "GEMINI_MODEL": "gemini-2.5-flash-lite", "GROQ_MODEL": "configured-model"}):
            with configured_model("gemini") as model:
                self.assertEqual(model.model, "gemini-2.5-flash-lite")
                self.assertEqual(model.google_api_key.get_secret_value(), "legacy-offline")
            with configured_model("groq") as model:
                self.assertEqual(model.model_name, "configured-model")

    def test_ambient_tracing_and_exception_cleanup(self):
        for provider in ("gemini", "groq"):
            with self.subTest(provider=provider), tracing_context(enabled=True):
                self.assertTrue(tracing_is_enabled())
                with self.assertRaisesRegex(ValueError, "example failure"):
                    with configured_model(provider) as model:
                        self.assertFalse(tracing_is_enabled())
                        client = model.client
                        raise ValueError("example failure")
                self.assertTrue(tracing_is_enabled())
                if provider == "gemini":
                    self.assertTrue(client._api_client._httpx_client.is_closed)
                    self.assertTrue(client._api_client._async_httpx_client.is_closed)
                else:
                    self.assertTrue(client._client.is_closed())
                    self.assertTrue(model.async_client._client.is_closed())

    def test_sync_context_rejects_event_loop_thread(self):
        async def attempt():
            with self.assertRaisesRegex(RuntimeError, "synchronous worker"):
                with configured_model("gemini"):
                    self.fail("Async use accepted")
        asyncio.run(attempt())

    def test_offline_invocation_does_not_create_langsmith_client(self):
        with patch("langchain_core.tracers.langchain.LangChainTracer", side_effect=AssertionError("External tracer forbidden")):
            for provider in ("gemini", "groq"):
                with self.subTest(provider=provider), configured_model(provider) as model:
                    result = ChatResult(generations=[ChatGeneration(message=AIMessage("Synthetic draft"))])
                    with patch.object(type(model), "_generate", return_value=result):
                        self.assertEqual(model.invoke(to_messages(DraftPrompt("Rules", "Brief"))).content, "Synthetic draft")

    def test_legacy_tracing_is_rejected_without_mutating_environment(self):
        for name in ("LANGCHAIN_TRACING", "LANGCHAIN_HANDLER"):
            with self.subTest(name=name), patch.dict(os.environ, {name: "true"}):
                with self.assertRaisesRegex(ConfigurationError, "legacy LangChain tracing"):
                    with configured_model("gemini"):
                        self.fail("Legacy tracing accepted")
                self.assertEqual(os.environ[name], "true")

    def test_ambient_tracer_is_removed_and_restored(self):
        sentinel = object()
        token = tracing_v2_callback_var.set(sentinel)
        try:
            with configured_model("groq"):
                self.assertIsNone(tracing_v2_callback_var.get())
            self.assertIs(tracing_v2_callback_var.get(), sentinel)
        finally:
            tracing_v2_callback_var.reset(token)


if __name__ == "__main__":
    unittest.main()
