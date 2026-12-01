import logging
from concurrent.futures import ThreadPoolExecutor
from Backend.models.score_response import Candidate, ComparisonResponse
from Backend.services.llm_service import ConfigurationError, LLMService
from Backend.services.prompt_service import PromptService
from Backend.services.score_service import ScoreService

logger = logging.getLogger(__name__)

class GenerationError(RuntimeError):
    pass

def review_candidates(source, candidates, warnings=None) -> ComparisonResponse:
    warnings = list(warnings or [])
    model = LLMService.judge_model()
    recommended = None
    status = "unavailable"
    try:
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
        logger.warning("Editorial judge unavailable")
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
        prompt = PromptService.build_prompt(source.learning_text, source.style, source.audience)
        candidates, warnings, failures = [], [], []
        specs = [
            ("draft-a", "gemini", LLMService.generate_gemini),
            ("draft-b", "groq", LLMService.generate_groq),
        ]
        # The two generation calls run concurrently, then one judge call compares them.
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [
                (cid, provider, LLMService.model_for(provider),
                 pool.submit(fn, prompt, model=LLMService.model_for(provider)))
                for cid, provider, fn in specs
            ]
            for cid, provider, model, future in tasks:
                try:
                    post = LLMService._text(future.result())
                    candidates.append(Candidate(id=cid, provider=provider, model=model, post=post))
                except Exception as exc:
                    failures.append(exc)
                    reason = "is not configured" if isinstance(exc, ConfigurationError) else "could not return a draft"
                    warnings.append(f"{provider.title()} {reason}. Comparison is incomplete.")
                    logger.warning("Candidate generation unavailable: %s", provider)
        if not candidates:
            if all(isinstance(exc, ConfigurationError) for exc in failures):
                raise ConfigurationError("No generators configured")
            raise GenerationError("No drafts available")
        if len(candidates) == 1:
            warnings.append("Only one draft is available. Its review does not establish a winner across models.")
        return review_candidates(source, candidates, warnings)
