"""Production generation workflow. Each invocation owns its request state."""
from langgraph.graph import END, START, StateGraph

from backend.core.logging import event
from backend.schemas.post_request import PostRequest
from backend.schemas.score_response import ComparisonResponse
from backend.services.langchain_foundation import local_execution
from backend.workflows.generation.nodes import (
    fail_generation, final_response, prepare, route_after_writers, write_gemini, write_groq,
)
from backend.workflows.generation.state import GenerationState


def _build_graph():
    graph = StateGraph(GenerationState)
    graph.add_node("prepare", prepare)
    graph.add_node("gemini", write_gemini)
    graph.add_node("groq", write_groq)
    # The reducer already collected both updates. This barrier adds no state.
    graph.add_node("joined", lambda state: {})
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "gemini")
    graph.add_edge("prepare", "groq")
    graph.add_edge(["gemini", "groq"], "joined")
    graph.add_node("compare", final_response)
    graph.add_node("single", final_response)
    graph.add_node("failed", fail_generation)
    graph.add_conditional_edges("joined", route_after_writers)
    graph.add_edge("compare", END)
    graph.add_edge("single", END)
    graph.add_edge("failed", END)
    return graph.compile()


generation_graph = _build_graph()


async def run_generation(request: PostRequest) -> ComparisonResponse:
    event("generation_started", operation="generation")
    with local_execution():
        result = await generation_graph.ainvoke({"request": request}, config={"callbacks": []})
    return result["response"]
