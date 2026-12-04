import json
from backend.services.prompt_service import DraftPrompt
from backend.core.exceptions import MalformedProviderResponse
import httpx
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
        if not response.candidates or response.candidates[0].finish_reason != types.FinishReason.STOP:
            raise MalformedProviderResponse("Provider did not complete the response")
        return LLMService._judge_text(response.text) if schema else LLMService._text(response.text)

    @staticmethod
    def generate_groq(prompt: str | DraftPrompt, *, model: str | None = None) -> str:
        key = settings.api_key("groq")
        with httpx.Client(timeout=httpx.Timeout(35, connect=10)) as client:
            response = client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": model or LLMService.model_for("groq"),
                    "messages": ([{"role": "system", "content": prompt.system},
                                  {"role": "user", "content": prompt.user}] if isinstance(prompt, DraftPrompt)
                                 else [{"role": "user", "content": prompt}]),
                    "max_completion_tokens": 4096,
                },
            )
            response.raise_for_status()
            try:
                choice = response.json()["choices"][0]
                finish_reason = choice["finish_reason"]
                content = choice["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError):
                raise MalformedProviderResponse("Provider returned malformed draft data") from None
        if finish_reason != "stop":
            raise MalformedProviderResponse("Provider did not complete the draft")
        return LLMService._text(content)
