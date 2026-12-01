from contextvars import copy_context
from concurrent.futures import ThreadPoolExecutor
from backend.schemas.score_response import Candidate, ComparisonResponse
from backend.services.llm_service import ConfigurationError, LLMService
from backend.services.prompt_service import PromptService
from backend.services.score_service import ScoreService

from backend.core.logging import event, operation


def generate_candidate(fn, prompt, model, provider):
    with operation("provider_generation", provider, model):
        return LLMService._text(fn(prompt, model=model))

class GenerationError(RuntimeError):
    pass

def review_candidates(source, candidates, warnings=None) -> ComparisonResponse:
    warnings = list(warnings or [])
    model = LLMService.judge_model()
    recommended = None
    status = "unavailable"
    try:
        with operation("judge_evaluation", "gemini", model):
            judged = ScoreService.review(source, candidates, model=model)
        reviews = {review.candidate_id: review for review in judged.reviews}
        for candidate in candidates:
            candidate.review = reviews[candidate.id]
            candidate.overall_score = candidate.review.scores.overall()
        # Stable candidate order breaks exact ties. Highest grounding wins a score tie.
        selected = max(candidates, key=lambda c: (c.overall_score, c.review.scores.grounding))
        recommended = selected.id
        status = "reviewed"
    except Exception:
        # The operation boundary already recorded the safe failure category.
        selected = candidates[0]
        warnings.append("Judge review is unavailable. This draft is unranked; review it yourself or retry the review.")
    return ComparisonResponse(
        post=selected.post, selected_candidate_id=selected.id,
        recommended_candidate_id=recommended, candidates=candidates,
        judge_status=status, judge_model=model, warnings=warnings,
    )

class ComparisonService:
    @staticmethod
    def generate(source) -> ComparisonResponse:
        event("generation_started", operation="generation")
        prompt = PromptService.build_prompt(source.learning_text, source.style, source.audience)
        candidates, warnings, failures = [], [], []
        specs = [
            ("draft-a", "gemini", LLMService.generate_gemini),
            ("draft-b", "groq", LLMService.generate_groq),
        ]
        # The two generation calls run concurrently, then one judge call compares them.
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = []
            for cid, provider, fn in specs:
                model = LLMService.model_for(provider)
                tasks.append((cid, provider, model, pool.submit(copy_context().run, generate_candidate, fn, prompt, model, provider)))
            for cid, provider, model, future in tasks:
                try:
                    post = LLMService._text(future.result())
                    candidates.append(Candidate(id=cid, provider=provider, model=model, post=post))
                except Exception as exc:
                    failures.append(exc)
                    reason = "is not configured" if isinstance(exc, ConfigurationError) else "could not return a draft"
                    warnings.append(f"{provider.title()} {reason}. Comparison is incomplete.")
                    # Worker diagnostics already recorded this failure.
        if not candidates:
            if all(isinstance(exc, ConfigurationError) for exc in failures):
                raise ConfigurationError("No generators configured")
            raise GenerationError("No drafts available")
        if len(candidates) == 1:
            event("partial_generation_recovered", operation="generation")
            warnings.append("Only one draft is available. Its review does not establish a winner across models.")
        return review_candidates(source, candidates, warnings)
