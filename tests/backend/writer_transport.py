"""Offline HTTP boundary for real pinned SDK serialization and retry tests."""
import json
import os
from contextlib import ExitStack, contextmanager
from unittest.mock import patch

import httpx


def gemini_reply(text="Gemini draft", finish="STOP", *, parts=None, usage=None):
    result = {"candidates": [{"index": 0, "content": {"role": "model", "parts": parts if parts is not None else [{"text": text}]},
                               "finishReason": finish}], "modelVersion": "gemini-2.5-flash"}
    if usage is not None:
        result["usageMetadata"] = usage
    return result


def groq_reply(text="Groq draft", finish="stop", *, usage=None):
    result = {"id": "offline", "object": "chat.completion", "created": 0, "model": "openai/gpt-oss-120b",
              "choices": [{"index": 0, "finish_reason": finish,
                           "message": {"role": "assistant", "content": text, "reasoning": "PRIVATE_REASONING"}}]}
    if usage is not None:
        result["usage"] = usage
    return result


@contextmanager
def offline_transport(respond=None):
    """Capture built HTTP requests; no DNS/socket or real provider is allowed."""
    requests = []

    def handle(transport, request):
        body = json.loads(request.content)
        requests.append((request, body))
        if respond:
            reply = respond(request, body)
            if isinstance(reply, httpx.Response):
                return reply
        else:
            reply = groq_reply() if request.url.host == "api.groq.com" else gemini_reply()
        return httpx.Response(200, json=reply, request=request)

    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {
            "GEMINI_API_KEY": "offline-unused", "GROQ_API_KEY": "offline-unused",
            "GEMINI_MODEL": "gemini-2.5-flash", "GROQ_MODEL": "openai/gpt-oss-120b",
            "JUDGE_MODEL": "gemini-2.5-flash", "LANGCHAIN_TRACING": "false",
            "LANGCHAIN_HANDLER": "false", "LANGSMITH_TRACING": "true",
            "LANGCHAIN_TRACING_V2": "true", "LANGSMITH_API_KEY": "offline-unused",
        }))
        stack.enter_context(patch.object(httpx.HTTPTransport, "handle_request", handle))
        for target in ("socket.socket.connect", "socket.create_connection", "socket.getaddrinfo",
                       "httpx.AsyncHTTPTransport.handle_async_request",
                       "langchain_core.tracers.langchain.LangChainTracer",
                       "langsmith.Client.create_run", "langsmith.Client.batch_ingest_runs"):
            stack.enter_context(patch(target, side_effect=AssertionError("External request or trace forbidden")))
        yield requests
