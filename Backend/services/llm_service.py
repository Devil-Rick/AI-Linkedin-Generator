import os
from dotenv import load_dotenv

load_dotenv()

class ConfigurationError(RuntimeError):
    pass

class LLMService:
    @staticmethod
    def generate_gemini(prompt: str) -> str:
        key = os.getenv("GEMINI_API_KEY") or os.getenv("Gemini_API_Key")
        if not key:
            raise ConfigurationError("Missing Gemini API key")
        from google import genai
        from google.genai import types
        with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=45000)) as client:
            response = client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), contents=prompt
            )
        if not isinstance(response.text, str) or not response.text.strip():
            raise ValueError("Provider returned an empty post")
        return response.text.strip()
