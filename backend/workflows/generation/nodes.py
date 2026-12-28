"""Generation node functions. Scheduling belongs to the graph."""
from typing import Literal, TypedDict

from langgraph.types import StreamWriter

from backend.core.exceptions import error_category
from backend.schemas.score_response import Candidate, ComparisonResponse
from backend.services.comparison_service import failure_warning, finish_generation, generate_candidate, prepare_writing, raise_no_drafts
from backend.services.llm_service import LLMService
from backend.services.prompt_service import DraftPrompt
from backend.workflows.generation.state import CandidateId, GenerationState, Outcomes, PreparedPrompts


def prepare(state: GenerationState, writer: StreamWriter = lambda _: None) -> PreparedPrompts:
    writer({"type": "preparation_started"})
    primary, alternative, style = prepare_writing(state["request"], state.get("brand"))
    writer({"type": "preparation_completed"})
    result: PreparedPrompts = {"gemini_prompt": primary, "groq_prompt": alternative}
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
    response: ComparisonResponse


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
    response = finish_generation(state["request"], candidates, warnings)
    if state.get("applied_style"):
        response = response.model_copy(update={"applied_style": state["applied_style"]})
    outcome = "evaluation_completed" if response.judge_status == "reviewed" else "evaluation_unavailable"
    writer({"type": outcome})
    return {"response": response}


def fail_generation(state: GenerationState):
    raise_no_drafts(all(result == "configuration" for result in state["outcomes"].values()))
