"""One request-local refinement, with no mutation of generation candidates."""
from dataclasses import dataclass
from typing import Literal, NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from backend.core.exceptions import error_category
from backend.core.logging import event, operation
from backend.schemas.post_request import PostRequest
from backend.schemas.brand_dna import AppliedStyle
from backend.schemas.writing_intelligence import Entity, EvidenceIntegrityError
from backend.services.langchain_foundation import local_execution
from backend.services.llm_service import LLMService
from backend.services.nlp_service import analyze_text
from backend.services.prompt_service import DraftPrompt
from backend.services.refinement_prompt import DIRECTIONS, ReviewedDraft, build_refinement_prompt
from backend.services.writing_quality import Finding, analyze_candidates


@dataclass(frozen=True)
class RefinementRequest:
    brief: PostRequest
    editor: str
    candidate_id: Literal["draft-a", "draft-b"]
    intention: str
    reviewed: ReviewedDraft | None = None
    applied_style: AppliedStyle | None = None
    evidence: str = ""


@dataclass(frozen=True)
class RefinementResult:
    status: Literal["invalid_request", "preview_available", "no_change", "provider_failure", "invalid_output"]
    preview: str | None = None
    warnings: tuple[Finding, ...] = ()
    category: str | None = None


class RefinementState(TypedDict):
    request: RefinementRequest
    prompt: NotRequired[DraftPrompt]
    source_entities: NotRequired[list[Entity]]
    result: NotRequired[RefinementResult]


def prepare(state: RefinementState) -> dict:
    request = state["request"]
    if (request.candidate_id not in ("draft-a", "draft-b") or request.intention not in DIRECTIONS
            or not request.editor.strip() or len(request.editor) > 12000):
        return {"result": RefinementResult("invalid_request")}
    source = request.brief.learning_text
    profile = report = None
    try:
        profile = analyze_text(source)
        report = analyze_candidates(source, [request.editor], source_entities=profile.entities).reports[0]
    except (EvidenceIntegrityError, ValidationError):
        event("refinement_analysis_fallback", operation="refinement", category="invalid_analysis_evidence")
        profile = None
    prompt = build_refinement_prompt(request.brief, request.editor, request.intention,
                                     profile=profile, report=report, reviewed=request.reviewed,
                                     applied=request.applied_style, evidence=request.evidence)
    return {"prompt": prompt, **({"source_entities": profile.entities} if profile is not None else {})}


def route(state: RefinementState) -> Literal["write", "stop"]:
    return "stop" if "result" in state else "write"


def write(state: RefinementState) -> dict:
    request = state["request"]
    provider = "gemini" if request.candidate_id == "draft-a" else "groq"
    writer = LLMService.generate_gemini if provider == "gemini" else LLMService.generate_groq
    model = LLMService.model_for(provider)
    try:
        with operation("refinement_writer", provider, model):
            preview = writer(state["prompt"], model=model)
    except Exception as error:
        category = error_category(error)
        if category == "unexpected_internal_failure":
            raise
        status = "invalid_output" if category in {"malformed_provider_response", "invalid_structured_output"} else "provider_failure"
        return {"result": RefinementResult(status, category=category)}
    if preview.strip() == request.editor.strip():
        return {"result": RefinementResult("no_change")}
    warnings = ()
    if "source_entities" in state:
        try:
            report = analyze_candidates(request.brief.learning_text, [preview],
                                        source_entities=state["source_entities"]).reports[0]
            warnings = tuple(f for f in report.findings if f.kind in {"draft_only_term", "new_number"})
        except (EvidenceIntegrityError, ValidationError):
            event("refinement_advisories_unavailable", operation="refinement", category="invalid_analysis_evidence")
    return {"result": RefinementResult("preview_available", preview, warnings)}


def _build_graph():
    graph = StateGraph(RefinementState)
    graph.add_node("prepare", prepare)
    graph.add_node("write", write)
    graph.add_edge(START, "prepare")
    graph.add_conditional_edges("prepare", route, {"stop": END, "write": "write"})
    graph.add_edge("write", END)
    return graph.compile()


refinement_graph = _build_graph()


async def run_refinement(request: RefinementRequest) -> RefinementResult:
    with local_execution():
        state = await refinement_graph.ainvoke({"request": request}, config={"callbacks": []})
    return state["result"]
