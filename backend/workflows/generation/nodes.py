"""Generation node functions. Scheduling belongs to the graph."""
from typing import Literal, TypedDict

from backend.core.exceptions import error_category
from backend.schemas.score_response import Candidate, ComparisonResponse
from backend.services.comparison_service import failure_warning, finish_generation, generate_candidate, prepare_prompts, raise_no_drafts
from backend.services.llm_service import LLMService
from backend.services.prompt_service import DraftPrompt
from backend.workflows.generation.state import CandidateId, GenerationState, Outcomes, PreparedPrompts


def prepare(state: GenerationState) -> PreparedPrompts:
    primary, alternative = prepare_prompts(state["request"])
    return {"gemini_prompt": primary, "groq_prompt": alternative}


class WriterUpdate(TypedDict):
    outcomes: Outcomes


def _write(provider: Literal["gemini", "groq"], cid: CandidateId, prompt: DraftPrompt) -> WriterUpdate:
    model = LLMService.model_for(provider)
    writer = LLMService.generate_gemini if provider == "gemini" else LLMService.generate_groq
    try:
        post = generate_candidate(writer, prompt, model, provider)
    except Exception as error:
        category = error_category(error)
        if category == "unexpected_internal_failure":
            raise
        return {"outcomes": {cid: "configuration" if category == "missing_configuration" else "generation"}}
    return {"outcomes": {cid: Candidate(id=cid, provider=provider, model=model, post=post)}}


def write_gemini(state: GenerationState) -> WriterUpdate:
    return _write("gemini", "draft-a", state["gemini_prompt"])


def write_groq(state: GenerationState) -> WriterUpdate:
    return _write("groq", "draft-b", state["groq_prompt"])


class ResponseUpdate(TypedDict):
    response: ComparisonResponse


def route_after_writers(state: GenerationState) -> Literal["compare", "single", "failed"]:
    count = sum(isinstance(result, Candidate) for result in state["outcomes"].values())
    if count == 2:
        return "compare"
    return "single" if count else "failed"


def final_response(state: GenerationState) -> ResponseUpdate:
    candidates = []
    warnings = []
    for cid, result in state["outcomes"].items():
        if isinstance(result, Candidate):
            # The shared review function annotates candidates. Keep writer state pristine.
            candidates.append(result.model_copy())
        else:
            provider = "gemini" if cid == "draft-a" else "groq"
            warnings.append(failure_warning(provider, result == "configuration"))
    return {"response": finish_generation(state["request"], candidates, warnings)}


def fail_generation(state: GenerationState):
    raise_no_drafts(all(result == "configuration" for result in state["outcomes"].values()))
