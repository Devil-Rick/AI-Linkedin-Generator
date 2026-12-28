"""Synthetic writers and Judge. Run only inside the isolated browser lab."""
import json
import os
from unittest.mock import patch

import uvicorn

from backend.main import app
from backend.services.llm_service import LLMService
from tests.backend.test_api import report

counts = {"gemini": 0, "groq": 0, "judge": 0}


@app.get("/fixture/counts")
def counters():
    return counts


def gemini(prompt, *, model=None, schema=None):
    if schema is not None:
        counts["judge"] += 1
        payload = json.loads(prompt.split("Payload:\n")[-1])
        return json.dumps({"reviews": [report(c["candidate_id"], 9 if c["candidate_id"] == "draft-a" else 7)
                                       for c in payload["candidates"]]})
    return write("gemini", prompt, model=model)


def write(provider, prompt, *, model):
    counts[provider] += 1
    body = json.loads(prompt.user)
    if "editor" in body:
        return "I moved the network call outside the transaction. Production results are still unknown."
    return "I moved the network call outside the PostgreSQL transaction. Lock waits dropped in staging. We still need production measurements."


if __name__ == "__main__":
    if os.getenv("POSTGRES_DB") != "postwave_day10_lab" or os.getenv("POSTGRES_HOST") != "127.0.0.1":
        raise RuntimeError("Requires isolated loopback lab")
    with patch.object(LLMService, "generate_gemini", side_effect=gemini), \
         patch.object(LLMService, "_generate_writer", side_effect=write):
        uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
