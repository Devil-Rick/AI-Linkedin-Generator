"""Run with python -m backend.examples.day06_graph_foundation inside Docker."""
import asyncio
from typing import Annotated, Literal, NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context


DraftId = Literal["draft-a", "draft-b"]
DRAFT_IDS: tuple[DraftId, ...] = ("draft-a", "draft-b")


def merge_drafts(left: dict[DraftId, str], right: dict[DraftId, str]) -> dict[DraftId, str]:
    if left.keys() & right.keys():
        raise ValueError("Two writers supplied the same draft ID")
    return left | right


class State(TypedDict):
    source: str
    available: tuple[DraftId, ...]
    drafts: Annotated[dict[DraftId, str], merge_drafts]
    review_ids: NotRequired[list[DraftId]]
    status: NotRequired[str]


def fixture_writer(candidate_id: DraftId, opening: str):
    def write(state: State):
        drafts = {}
        if candidate_id in state["available"]:
            drafts[candidate_id] = f"{opening} {state['source']}"
        return {"drafts": drafts}

    return write


def collect(state: State):
    return {"review_ids": [cid for cid in DRAFT_IDS if cid in state["drafts"]]}


def route(state: State) -> Literal["review", "unavailable"]:
    return "review" if state["review_ids"] else "unavailable"


def review(state: State):
    return {"status": "comparison ready" if len(state["review_ids"]) == 2 else "single draft ready"}


def unavailable(state: State):
    return {"status": "no drafts"}


def build_graph():
    builder = StateGraph(State)
    builder.add_node("gemini", fixture_writer("draft-a", "What I learned:"))
    builder.add_node("groq", fixture_writer("draft-b", "My takeaway:"))
    builder.add_node("collect", collect)
    builder.add_node("review", review)
    builder.add_node("unavailable", unavailable)
    builder.add_edge(START, "gemini")
    builder.add_edge(START, "groq")
    builder.add_edge(["gemini", "groq"], "collect")
    builder.add_conditional_edges("collect", route)
    builder.add_edge("review", END)
    builder.add_edge("unavailable", END)
    return builder.compile()


async def main():
    with tracing_context(enabled=False):
        graph = build_graph()
        for available, expected in (
            (DRAFT_IDS, "comparison ready"),
            (("draft-a",), "single draft ready"),
            (("draft-b",), "single draft ready"),
            ((), "no drafts"),
        ):
            initial: State = {"source": "I simplified the release checklist.", "available": available, "drafts": {}}
            # invoke blocks its caller. Use a worker here so the demo loop stays free.
            sync = await asyncio.to_thread(graph.invoke, initial)
            asynchronous = await graph.ainvoke(initial)
            assert sync == asynchronous
            assert sync["status"] == expected and sync["review_ids"] == list(available)
            assert all(initial["source"] in draft for draft in sync["drafts"].values())
            print(expected, sync["review_ids"])


if __name__ == "__main__":
    asyncio.run(main())
