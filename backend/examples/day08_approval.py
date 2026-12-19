"""Run with python -m backend.examples.day08_approval."""
from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class Revision(TypedDict, total=False):
    revision_id: str
    original: str
    proposal: str
    decision: Literal["accept", "reject"]
    status: str


def prepare(state: Revision):
    return {"proposal": state["original"].replace("utilized", "used")}


def approval(state: Revision):
    print("Review node entered:", state["revision_id"])
    decision = interrupt({"proposal": state["proposal"], "choices": ["accept", "reject"]})
    if decision not in ("accept", "reject"):
        raise ValueError("Expected accept or reject")
    return {"decision": decision}


def build_graph(accepted: dict[str, str]):
    def accept(state: Revision):
        # A revision ID identifies one immutable proposal in this fixture.
        accepted.setdefault(state["revision_id"], state["proposal"])
        return {"status": "accepted"}

    def reject(state: Revision):
        return {"status": "rejected"}

    graph = StateGraph(Revision)
    graph.add_node("prepare", prepare)
    graph.add_node("approval", approval)
    graph.add_node("accept", accept)
    graph.add_node("reject", reject)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "approval")
    graph.add_conditional_edges("approval", lambda state: state["decision"],
                                {"accept": "accept", "reject": "reject"})
    graph.add_edge("accept", END)
    graph.add_edge("reject", END)
    return graph.compile(checkpointer=InMemorySaver())


def main():
    accepted = {}
    graph = build_graph(accepted)
    threads = {}
    for name, original in [("A", "We utilized a checklist."), ("B", "I utilized a timer.")]:
        config = {"configurable": {"thread_id": f"editorial-{name}"}}
        threads[name] = config
        paused = graph.invoke({"revision_id": name, "original": original}, config)
        snapshot = graph.get_state(config)
        print(name, paused["__interrupt__"][0].value, "next:", snapshot.next)
        assert snapshot.next == ("approval",)
        assert snapshot.values["proposal"] == original.replace("utilized", "used")
    assert not accepted

    graph.invoke(Command(resume="accept"), threads["A"])
    assert graph.get_state(threads["B"]).next == ("approval",)
    graph.invoke(Command(resume="reject"), threads["B"])
    for name, config in threads.items():
        snapshot = graph.get_state(config)
        history = list(graph.get_state_history(config))
        print(name, snapshot.values["status"], "history (newest first):",
              [step.next for step in history])
        assert not snapshot.next
        assert snapshot.values["status"] == {"A": "accepted", "B": "rejected"}[name]
        assert all(step.values.get("revision_id", name) == name for step in history)

    # Replay from just before the accept node, exercising the actual write twice.
    before_accept = next(step for step in graph.get_state_history(threads["A"])
                         if step.next == ("accept",))
    graph.invoke(None, before_accept.config)
    assert accepted == {"A": "We used a checklist."}
    print("Accepted revisions after replay:", accepted)


if __name__ == "__main__":
    main()
