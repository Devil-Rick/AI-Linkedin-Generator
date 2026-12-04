"""Day 4 writer model configuration and resource ownership.

The synchronous context owns every client. Keep construction and any future
invocation inside it; do not retain the yielded model after the context exits.
"""
import asyncio
import os
from contextlib import ExitStack, contextmanager
from typing import Iterator, Literal

import groq
import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.tracers.context import tracing_v2_callback_var
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import _handle_client_error, _response_to_result
from langchain_groq import ChatGroq
from langsmith import tracing_context
from google.genai.errors import ClientError
from backend.core.exceptions import MalformedProviderResponse

from backend.services.model_response import google_token_counts
from backend.core import config as settings
from backend.services.prompt_service import DraftPrompt


@contextmanager
def local_execution() -> Iterator[None]:
    """Disable automatic cloud tracing; reject unsupported legacy tracing flags."""
    if any(os.getenv(name, "").lower() not in {"", "0", "false"}
           for name in ("LANGCHAIN_TRACING", "LANGCHAIN_HANDLER")):
        raise settings.ConfigurationError("Disable legacy LangChain tracing before local execution")
    token = tracing_v2_callback_var.set(None)
    try:
        with tracing_context(enabled=False):
            yield
    finally:
        tracing_v2_callback_var.reset(token)


def to_messages(prompt: DraftPrompt) -> list[BaseMessage]:
    """Copy final strings into message objects without interpreting templates."""
    return [SystemMessage(content=prompt.system), HumanMessage(content=prompt.user)]


class _DefaultTemperatureGemini(ChatGoogleGenerativeAI):
    # Both pinned wrappers otherwise default to 0.7. None preserves SDK omission.
    temperature: float | None = None

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        # The pinned adapter rstrips newlines from EACH nonstream text part and
        # fills missing token counts with zero. Retain provider parsing/metadata,
        # but preserve original text parts and numeric usage provenance here.
        request = self._prepare_request(messages, stop=stop, **kwargs)
        try:
            raw = self.client.models.generate_content(**request)
        except ClientError as error:
            _handle_client_error(error, request)
        result = _response_to_result(raw)
        for candidate, generation in zip(raw.candidates or [], result.generations):
            blocks = []
            for part in candidate.content.parts or [] if candidate.content else []:
                fields = part.model_dump(exclude_none=True)
                if set(fields) - {"text", "thought", "thought_signature"}:
                    blocks.append({"type": "unsupported"})
                elif part.text is not None:
                    blocks.append({"type": "thinking", "thinking": part.text} if part.thought
                                  else {"type": "text", "text": part.text})
            generation.message.content = blocks
            generation.message.response_metadata["postwave_token_counts"] = google_token_counts(raw.usage_metadata)
        return result


class _DefaultTemperatureGroq(ChatGroq):
    temperature: float | None = None
    # Native requests did not choose a service tier. The wrapper otherwise
    # injects on_demand; leave tier selection to the provider as before.
    service_tier: Literal["on_demand", "flex", "auto", "performance"] | None = None

    @property
    def _default_params(self) -> dict:
        params = super()._default_params
        # Groq's wrapper includes None; remove the field rather than sending null.
        if self.temperature is None:
            params.pop("temperature", None)
        return {key: value for key, value in params.items() if value is not None}

    def _create_chat_result(self, response, params):
        payload = response if isinstance(response, dict) else response.model_dump()
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or any(
                not isinstance(choice, dict) or not isinstance(choice.get("message"), dict)
                for choice in choices):
            raise MalformedProviderResponse("Provider returned malformed draft data")
        return super()._create_chat_result(response, params)


@contextmanager
def configured_model(provider: Literal["gemini", "groq"], *, model: str | None = None) -> Iterator[BaseChatModel]:
    """Lazily construct a call-scoped synchronous writer, without invoking it.

    Async execution is deliberately deferred. Reject use on an event-loop thread
    before allocating clients because cleanup below runs async close methods.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        raise RuntimeError("Use configured_model from a synchronous worker")

    model_id = model or settings.model_for(provider)
    key = settings.api_key(provider)
    # A context override takes precedence over inherited LangSmith tracing flags
    # and ambient trace parents. It does not mutate process-wide environment.
    with local_execution(), ExitStack() as resources:
        if provider == "gemini":
            model = _DefaultTemperatureGemini(
                model=model_id, api_key=key, vertexai=False,
                temperature=None, max_output_tokens=4096,
                timeout=35, max_retries=1,
            )
            resources.callback(model.client.close)
            resources.callback(lambda: asyncio.run(model.client.aio.aclose()))
        else:
            timeout = httpx.Timeout(35, connect=10)
            # Supply both completion resources so ChatGroq does not allocate
            # unowned SDK clients during its Pydantic initialization validator.
            sync = resources.enter_context(groq.Groq(
                api_key=key, base_url="https://api.groq.com", timeout=timeout, max_retries=0,
            ))
            asynchronous = groq.AsyncGroq(api_key=key, base_url="https://api.groq.com", timeout=timeout, max_retries=0)
            resources.callback(lambda: asyncio.run(asynchronous.close()))
            model = _DefaultTemperatureGroq(
                model=model_id, api_key=key, temperature=None,
                timeout=timeout, max_retries=0,
                model_kwargs={"max_completion_tokens": 4096},
                client=sync.chat.completions,
                async_client=asynchronous.chat.completions,
            )
        yield model
