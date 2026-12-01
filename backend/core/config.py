"""Environment-backed settings; values are read on demand, never cached."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


class ConfigurationError(RuntimeError):
    pass


def model_for(provider: str) -> str:
    if provider == "gemini":
        return os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"
    if provider == "groq":
        return os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"
    raise ConfigurationError("Unsupported provider")


def judge_model() -> str:
    return os.getenv("JUDGE_MODEL", "").strip() or model_for("gemini")


def api_key(provider: str) -> str:
    if provider == "gemini":
        key = os.getenv("GEMINI_API_KEY") or os.getenv("Gemini_API_Key")
    elif provider == "groq":
        key = os.getenv("GROQ_API_KEY")
    else:
        raise ConfigurationError("Unsupported provider")
    if not key or not key.strip():
        raise ConfigurationError(f"Missing {provider.title()} API key")
    return key
