"""Production generation workflow. Each invocation owns its request state."""
from collections.abc import AsyncIterator
from contextlib import aclosing
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from backend.services.knowledge_context import KnowledgeScope
from backend.core.logging import event, request_id
from backend.core.config import ConfigurationError
from backend.services.comparison_service import GenerationError
from backend.workflows.generation.events import Completed, Failed, GenerationEvent, Started, progress_adapter
from backend.schemas.post_request import PostRequest
from backend.schemas.brand_dna import AppliedStyle
from backend.schemas.score_response import GenerationResponse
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


async def run_generation(request: PostRequest, *, brand: AppliedStyle | None = None,
                         scope: KnowledgeScope | None = None) -> GenerationResponse:
    event("generation_started", operation="generation")
    with local_execution():
        result = await generation_graph.ainvoke({"request": request, "brand": brand, "scope": scope}, config={"callbacks": []})
    return result["response"]


async def stream_generation(request: PostRequest, *, brand: AppliedStyle | None = None,
                            scope: KnowledgeScope | None = None) -> AsyncIterator[GenerationEvent]:
    """Consume one graph invocation, projecting only validated public events."""
    correlation = request_id.get() or str(uuid4())
    seq = 1
    event("generation_started", operation="generation")
    yield Started(request_id=correlation, seq=seq)
    response = None
    try:
        with local_execution():
            updates = generation_graph.astream(
                {"request": request, "brand": brand, "scope": scope}, config={"callbacks": []},
                stream_mode=["custom", "updates"], output_keys=["response"],
            )
            async with aclosing(updates):
                async for mode, data in updates:
                    if mode == "custom":
                        progress = progress_adapter.validate_python(
                            {**data, "request_id": correlation, "seq": seq + 1}
                        )
                        seq += 1
                        yield progress
                    else:
                        for update in data.values():
                            if update and "response" in update:
                                response = update["response"]
        terminal = Completed(request_id=correlation, seq=seq + 1, response=response)
    except Exception as error:
        if isinstance(error, ConfigurationError):
            category = "configuration"
        elif isinstance(error, GenerationError):
            category = "generation"
        else:
            category = "internal"
        event("generation_failed", operation="generation", category=category)
        terminal = Failed(request_id=correlation, seq=seq + 1, category=category)
    yield terminal
