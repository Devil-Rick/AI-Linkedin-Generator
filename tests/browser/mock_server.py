"""Explicit opt-in verification server; never selected by application Compose."""
import json
from threading import Barrier
from unittest.mock import patch

import uvicorn
from backend.main import app
from backend.core.logging import request_id
from backend.services.llm_service import LLMService
from tests.backend.test_api import report

barrier = Barrier(2)


def gemini(prompt, *, model=None, schema=None):
    assert request_id.get()
    if schema:
        data = json.loads(prompt.split("Payload:\n", 1)[1])
        if "unavailable" in data["source"]:
            return "not JSON"
        return json.dumps({"reviews": [
            report(c["candidate_id"], 8 if c["candidate_id"] == "edited-draft"
                   else 9 if c["candidate_id"] == "draft-b" else 7)
            for c in data["candidates"]
        ]})
    assert json.loads(prompt.user)["source"] and "Return only the draft" in prompt.system
    barrier.wait(timeout=5)
    return "gemini draft: a practical lesson."


def groq(prompt, *, model=None):
    assert request_id.get()
    barrier.wait(timeout=5)
    if "partial" in json.loads(prompt.user)["source"]:
        raise TimeoutError("Mock provider timeout")
    return "groq draft: a practical lesson."


if __name__ == "__main__":
    with patch.object(LLMService, "generate_gemini", side_effect=gemini), \
         patch.object(LLMService, "generate_groq", side_effect=groq):
        uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)
