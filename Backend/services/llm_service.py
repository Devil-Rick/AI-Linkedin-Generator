import os
import httpx
from dotenv import load_dotenv

load_dotenv()

class ConfigurationError(RuntimeError):
    pass

class LLMService:
    @staticmethod
    def model_for(provider: str) -> str:
        if provider == "gemini":
            return os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        if provider == "groq":
            return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        raise ConfigurationError("Unsupported provider")

    @staticmethod
    def judge_model() -> str:
        return os.getenv("JUDGE_MODEL", LLMService.model_for("gemini"))

    @staticmethod
    def _text(value) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > 12000:
            raise ValueError("Provider returned empty or oversized content")
        return value.strip()

    @staticmethod
    def generate_gemini(prompt: str, *, model: str | None = None, schema=None) -> str:
        key = os.getenv("GEMINI_API_KEY") or os.getenv("Gemini_API_Key")
        if not key:
            raise ConfigurationError("Missing Gemini API key")
        from google import genai
        from google.genai import types
        config = types.GenerateContentConfig(
            max_output_tokens=4096,
            **({"response_mime_type": "application/json", "response_json_schema": schema}
               if schema else {}),
        )
        with genai.Client(api_key=key, http_options=types.HttpOptions(
            timeout=35000, retry_options=types.HttpRetryOptions(attempts=1)
        )) as client:
            response = client.models.generate_content(
                model=model or LLMService.model_for("gemini"), contents=prompt, config=config
            )
        if not response.candidates or response.candidates[0].finish_reason != types.FinishReason.STOP:
            raise ValueError("Provider did not complete the response")
        return LLMService._text(response.text)

    @staticmethod
    def generate_groq(prompt: str, *, model: str | None = None) -> str:
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise ConfigurationError("Missing Groq API key")
        with httpx.Client(timeout=httpx.Timeout(35, connect=10)) as client:
            response = client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": model or LLMService.model_for("groq"),
                    "messages": [{"role": "user", "content": prompt}],
                    "max_completion_tokens": 4096,
                },
            )
            response.raise_for_status()
            choice = response.json()["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("Provider did not complete the draft")
        return LLMService._text(choice["message"]["content"])
