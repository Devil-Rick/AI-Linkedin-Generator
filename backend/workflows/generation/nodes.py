"""Generation node functions. Scheduling belongs to the graph."""
from typing import Literal, TypedDict

from langgraph.types import StreamWriter

from backend.core.exceptions import error_category
from backend.schemas.score_response import Candidate, GenerationResponse
from backend.schemas.knowledge import KnowledgeApplication
from backend.services.knowledge_context import retrieve_snapshot
from backend.services.historical_knowledge import seal_snapshot
from backend.services.comparison_service import (
    analyze_writing, failure_warning, finish_generation, generate_candidate, render_writing, raise_no_drafts,
)
from backend.services.llm_service import LLMService
from backend.services.prompt_service import DraftPrompt
from backend.workflows.generation.state import CandidateId, GenerationState, Outcomes, PreparedPrompts


def prepare(state: GenerationState, writer: StreamWriter = lambda _: None) -> PreparedPrompts:
    writer({"type": "preparation_started"})
    source = state["request"]
    profile, style = analyze_writing(source, state.get("brand"))
    scope = state.get("scope")
    snapshot = None
    if scope is not None:
        writer({"type": "retrieval_started"})
        snapshot = retrieve_snapshot(scope, source.learning_text, profile)
        writer({"type": "retrieval_completed", "outcome": snapshot.application.outcome,
                "passage_count": len(snapshot.application.references)})
    primary, alternative = render_writing(source, profile, style, snapshot)
    writer({"type": "preparation_completed"})
    result: PreparedPrompts = {"gemini_prompt": primary, "groq_prompt": alternative}
    if snapshot:
        result["knowledge"] = snapshot
    if style:
        result["applied_style"] = style
    return result


class WriterUpdate(TypedDict):
    outcomes: Outcomes


def _write(provider: Literal["gemini", "groq"], cid: CandidateId, prompt: DraftPrompt, emit: StreamWriter) -> WriterUpdate:
    emit({"type": "writer_started", "candidate_id": cid})
    model = LLMService.model_for(provider)
    writer = LLMService.generate_gemini if provider == "gemini" else LLMService.generate_groq
    try:
        post = generate_candidate(writer, prompt, model, provider)
    except Exception as error:
        category = error_category(error)
        if category == "unexpected_internal_failure":
            raise
        reason = "configuration" if category == "missing_configuration" else "generation"
        emit({"type": "writer_failed", "candidate_id": cid, "category": reason})
        return {"outcomes": {cid: reason}}
    candidate = Candidate(id=cid, provider=provider, model=model, post=post)
    emit({"type": "writer_completed", "candidate_id": cid})
    return {"outcomes": {cid: candidate}}


def write_gemini(state: GenerationState, writer: StreamWriter) -> WriterUpdate:
    return _write("gemini", "draft-a", state["gemini_prompt"], writer)


def write_groq(state: GenerationState, writer: StreamWriter) -> WriterUpdate:
    return _write("groq", "draft-b", state["groq_prompt"], writer)


class ResponseUpdate(TypedDict):
    response: GenerationResponse


def route_after_writers(state: GenerationState) -> Literal["compare", "single", "failed"]:
    count = sum(isinstance(result, Candidate) for result in state["outcomes"].values())
    if count == 2:
        return "compare"
    return "single" if count else "failed"


def final_response(state: GenerationState, writer: StreamWriter) -> ResponseUpdate:
    candidates = []
    warnings = []
    for cid, result in state["outcomes"].items():
        if isinstance(result, Candidate):
            # The shared review function annotates candidates. Keep writer state pristine.
            candidates.append(result.model_copy())
        else:
            provider = "gemini" if cid == "draft-a" else "groq"
            warnings.append(failure_warning(provider, result == "configuration"))
    writer({"type": "evaluation_started"})
    snapshot = state.get("knowledge")
    application = snapshot.application if snapshot else KnowledgeApplication(requested=False, outcome="disabled")
    if snapshot:
        application = seal_snapshot(application, state["request"], snapshot.evidence)
    if application.outcome == "unavailable":
        warnings.append("Knowledge Base unavailable. Drafts were generated without supporting passages.")
    comparison = finish_generation(state["request"], candidates, warnings,
                                   evidence=snapshot.evidence if snapshot else "")
    response = GenerationResponse(**comparison.model_dump(exclude={"applied_style"}),
                                  applied_style=state.get("applied_style"), knowledge=application)
    outcome = "evaluation_completed" if response.judge_status == "reviewed" else "evaluation_unavailable"
    writer({"type": outcome})
    return {"response": response}


def fail_generation(state: GenerationState):
    raise_no_drafts(all(result == "configuration" for result in state["outcomes"].values()))
