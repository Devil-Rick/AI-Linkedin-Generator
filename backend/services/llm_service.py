import json
from backend.services.prompt_service import DraftPrompt
from backend.core.exceptions import MalformedProviderResponse
from time import perf_counter
from backend.core.logging import event
from backend.services.langchain_foundation import configured_model, to_messages
from backend.services.model_response import final_text, google_token_counts, token_counts
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableLambda
from backend.core import config as settings
from backend.core.config import ConfigurationError
from backend.schemas.score_response import JUDGE_JSON_MAX_CHARS


class LLMService:
    model_for = staticmethod(settings.model_for)
    judge_model = staticmethod(settings.judge_model)

    @staticmethod
    def _text(value) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > 12000:
            raise MalformedProviderResponse("Provider returned empty or oversized content")
        return value.strip()

    @staticmethod
    def _judge_text(value: str) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > JUDGE_JSON_MAX_CHARS:
            raise MalformedProviderResponse("Provider returned empty or oversized judge content")
        try:
            json.loads(value)
        except (ValueError, RecursionError):
            raise MalformedProviderResponse("Provider returned malformed judge JSON") from None
        return value.strip()

    @staticmethod
    def generate_gemini(prompt: str | DraftPrompt, *, model: str | None = None, schema=None) -> str:
        if schema is None:
            return LLMService._generate_writer("gemini", prompt, model=model)
        # Judge stays on its original native SDK path, including its JSON bound.
        key = settings.api_key("gemini")
        from google import genai
        from google.genai import types
        config = types.GenerateContentConfig(
            max_output_tokens=4096,
            **({"system_instruction": prompt.system} if isinstance(prompt, DraftPrompt) else {}),
            **({"response_mime_type": "application/json", "response_json_schema": schema}
               if schema else {}),
        )
        with genai.Client(api_key=key, http_options=types.HttpOptions(
            timeout=35000, retry_options=types.HttpRetryOptions(attempts=1)
        )) as client:
            response = client.models.generate_content(
                model=model or LLMService.model_for("gemini"),
                contents=prompt.user if isinstance(prompt, DraftPrompt) else prompt, config=config
            )
        counts = google_token_counts(response.usage_metadata)
        if counts:
            event("judge_usage", operation="judge_evaluation", provider="gemini",
                  model=model or LLMService.judge_model(), **counts)
        if not response.candidates or response.candidates[0].finish_reason != types.FinishReason.STOP:
            raise MalformedProviderResponse("Provider did not complete the response")
        return LLMService._judge_text(response.text)

    @staticmethod
    def generate_groq(prompt: str | DraftPrompt, *, model: str | None = None) -> str:
        return LLMService._generate_writer("groq", prompt, model=model)

    @staticmethod
    def _generate_writer(provider: str, prompt: str | DraftPrompt, *, model: str | None) -> str:
        model_id = model or LLMService.model_for(provider)
        started = perf_counter()

        def messages_for_writer(value: str | DraftPrompt) -> list[BaseMessage]:
            if isinstance(value, DraftPrompt):
                return to_messages(value)
            return [HumanMessage(content=value)]

        def accept_response(response: AIMessage) -> str:
            counts = token_counts(response, provider)
            try:
                text = LLMService._text(final_text(response, provider))
            except MalformedProviderResponse:
                event("writer_response_rejected", operation="writer_response", provider=provider,
                      model=model_id, duration_ms=(perf_counter()-started)*1000, **counts)
                raise
            event("writer_response_accepted", operation="writer_response", provider=provider,
                  model=model_id, duration_ms=(perf_counter()-started)*1000, **counts)
            return text

        with configured_model(provider, model=model_id) as chat:
            chain = RunnableLambda(messages_for_writer) | chat | RunnableLambda(accept_response)
            return chain.invoke(prompt, config={"callbacks": []})
