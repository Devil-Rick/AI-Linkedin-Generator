"""Standalone loopback-only synthetic server for the Studio streaming browser check."""
from threading import Event
from unittest.mock import patch

import uvicorn

from backend.main import app
from backend.services.llm_service import LLMService
from backend.services.score_service import ScoreService

gate = Event()


@app.post("/fixture/release")
def release():
    gate.set()


@app.post("/fixture/hold")
def hold():
    gate.clear()


def write(provider, prompt, *, model):
    if "both unavailable" in prompt.user:
        raise TimeoutError()
    if provider == "groq" and "partial recovery" in prompt.user:
        raise TimeoutError()
    slow = "gemini" if "Groq finishes first" in prompt.user else "groq"
    if provider == slow and not gate.wait(30):
        raise TimeoutError()
    return f"A clearer checklist from {provider}."


if __name__ == "__main__":
    with patch.object(LLMService, "_generate_writer", side_effect=write), \
         patch.object(ScoreService, "review", side_effect=TimeoutError()):
        uvicorn.run(app, host="127.0.0.1", port=8000)
