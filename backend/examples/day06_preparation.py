"""Offline demonstration using synthetic professional experiences."""
import json

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from backend.schemas.post_request import PostRequest
from backend.workflows.generation.nodes import prepare
from backend.workflows.generation.state import GenerationState


def preparation_demo():
    builder = StateGraph(GenerationState)
    builder.add_node("prepare", prepare)
    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", END)
    return builder.compile()


if __name__ == "__main__":
    graph = preparation_demo()
    briefs = (
        "I felt nervous before the release. My teammate was relieved after the rollback. We still do not know why the deployment failed.",
        "I shortened our onboarding checklist after watching two colleagues use it. It might save time, but we have not measured the outcome yet.",
    )
    with tracing_context(enabled=False):
        for brief in briefs:
            request = PostRequest(learning_text=brief, audience="Engineering leads", style="Storytelling")
            result = graph.invoke({"request": request})
            for key in ("gemini_prompt", "groq_prompt"):
                print(key, json.loads(result[key].user))
