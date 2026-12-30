from typing import NoReturn
from time import perf_counter
from pydantic import ValidationError
from backend.schemas.writing_intelligence import EvidenceIntegrityError, WritingIntelligenceProfile
from backend.services.knowledge_context import KnowledgeSnapshot
from backend.services.nlp_service import analyze_text
from backend.schemas.score_response import ComparisonResponse
from backend.services.llm_service import ConfigurationError, LLMService
from backend.schemas.post_request import PostRequest
from backend.schemas.brand_dna import AppliedStyle
from backend.services.writing_context import select_style
from backend.services.prompt_service import DraftPrompt, PromptService
from backend.services.score_service import ScoreService

from backend.core.exceptions import error_category
from backend.core.logging import event, operation


def generate_candidate(fn, prompt, model, provider):
    with operation("provider_generation", provider, model):
        return LLMService._text(fn(prompt, model=model))

class GenerationError(RuntimeError):
    pass

def review_candidates(source, candidates, warnings=None, *, evidence="") -> ComparisonResponse:
    warnings = list(warnings or [])
    model = LLMService.judge_model()
    recommended = None
    status = "unavailable"
    try:
        with operation("judge_evaluation", "gemini", model):
            judged = ScoreService.review(source, candidates, model=model, **({"evidence": evidence} if evidence else {}))
    except Exception as error:
        if error_category(error) == "unexpected_internal_failure":
            raise
        # The operation boundary already recorded the safe failure category.
        selected = candidates[0]
        warnings.append("Judge review is unavailable. This draft is unranked; review it yourself or retry the review.")
    else:
        reviews = {review.candidate_id: review for review in judged.reviews}
        for candidate in candidates:
            candidate.review = reviews[candidate.id]
            candidate.overall_score = candidate.review.scores.overall()
        # Stable candidate order breaks exact ties. Highest grounding wins a score tie.
        selected = max(candidates, key=lambda c: (c.overall_score, c.review.scores.grounding))
        recommended = selected.id
        status = "reviewed"
    return ComparisonResponse(
        post=selected.post, selected_candidate_id=selected.id,
        recommended_candidate_id=recommended, candidates=candidates,
        judge_status=status, judge_model=model, warnings=warnings,
    )

def prepare_prompts(source: PostRequest) -> tuple[DraftPrompt, DraftPrompt]:
    primary, alternative, _ = prepare_writing(source, None)
    return primary, alternative


def prepare_writing(source: PostRequest, brand: AppliedStyle | None
                    ) -> tuple[DraftPrompt, DraftPrompt, AppliedStyle | None]:
    profile, style = analyze_writing(source, brand)
    primary, alternative = render_writing(source, profile, style)
    return primary, alternative, style


def analyze_writing(source: PostRequest, brand: AppliedStyle | None
                    ) -> tuple[WritingIntelligenceProfile | None, AppliedStyle | None]:
    started = perf_counter()
    try:
        profile = analyze_text(source.learning_text)
    except (EvidenceIntegrityError, ValidationError):
        # Invalid internally constructed context is a defect, not sparse input.
        event("nlp_evidence_defect", operation="source_analysis", category="invalid_analysis_evidence")
        profile = None
    except Exception:
        event("nlp_programming_defect", operation="source_analysis", category="unexpected_internal_failure")
        raise
    outcome = profile.status if profile is not None else "fallback"
    event("nlp_" + outcome, operation="source_analysis", duration_ms=(perf_counter()-started)*1000)
    return profile, select_style(brand, profile)


def render_writing(source: PostRequest, profile: WritingIntelligenceProfile | None,
                   style: AppliedStyle | None, knowledge: KnowledgeSnapshot | None = None
                   ) -> tuple[DraftPrompt, DraftPrompt]:
    started = perf_counter()
    primary, alternative = PromptService.build_prompts(source.learning_text, source.style, source.audience, profile,
                                                       **({"applied": style} if style else {}),
                                                       **({"knowledge": knowledge} if knowledge else {}))
    event("prompts_built", operation="prompt_construction", duration_ms=(perf_counter()-started)*1000)
    return primary, alternative


def failure_warning(provider: str, missing_configuration: bool) -> str:
    reason = "is not configured" if missing_configuration else "could not return a draft"
    return f"{provider.title()} {reason}. Comparison is incomplete."


def raise_no_drafts(all_unconfigured: bool) -> NoReturn:
    if all_unconfigured:
        raise ConfigurationError("No generators configured")
    raise GenerationError("No drafts available")


def finish_generation(source, candidates, warnings, *, evidence="") -> ComparisonResponse:
    if len(candidates) == 1:
        event("partial_generation_recovered", operation="generation")
        warnings.append("Only one draft is available. Its review does not establish a winner across models.")
    return review_candidates(source, candidates, warnings, evidence=evidence)
