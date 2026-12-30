from typing import Annotated, Literal
from backend.schemas.brand_dna import AppliedStyle
from backend.schemas.knowledge import KnowledgeApplication
from pydantic import BaseModel, ConfigDict, Field, model_validator

REVIEW_TEXT_MAX = 1500
REVIEW_ITEMS_MAX = 5
REVIEW_ID_MAX = 40
REVIEWS_MAX = 2
# Each review has an ID, rationale, five improvements and five concerns.
# A Unicode code point can require 12 ASCII characters as an escaped surrogate pair.
# Reserve 4096 characters for keys, punctuation, scores and formatting whitespace.
JUDGE_JSON_MAX_CHARS = REVIEWS_MAX * (REVIEW_ID_MAX + (1 + 2 * REVIEW_ITEMS_MAX) * REVIEW_TEXT_MAX) * 12 + 4096

Text = Annotated[str, Field(min_length=1, max_length=REVIEW_TEXT_MAX)]
Score = Annotated[int, Field(strict=True, ge=1, le=10)]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class Scores(StrictModel):
    grounding: Score
    audience_fit: Score
    hook: Score
    readability: Score
    actionability: Score

    def overall(self) -> float:
        # Grounding is weighted twice; do not trust a model-provided total.
        return round((2 * self.grounding + self.audience_fit + self.hook
                      + self.readability + self.actionability) / 6, 2)

class CandidateReview(StrictModel):
    candidate_id: str = Field(min_length=1, max_length=REVIEW_ID_MAX)
    scores: Scores
    rationale: Text
    improvements: list[Text] = Field(min_length=1, max_length=REVIEW_ITEMS_MAX)
    concerns: list[Text] = Field(max_length=REVIEW_ITEMS_MAX)

class JudgeOutput(StrictModel):
    reviews: list[CandidateReview] = Field(min_length=1, max_length=REVIEWS_MAX)

class Candidate(StrictModel):
    id: str
    provider: str
    model: str
    post: str = Field(min_length=1, max_length=12000)
    review: CandidateReview | None = None
    overall_score: float | None = None

class ComparisonResponse(StrictModel):
    applied_style: AppliedStyle | None = Field(None, exclude_if=lambda value: value is None)
    post: str
    selected_candidate_id: str
    recommended_candidate_id: str | None
    candidates: list[Candidate] = Field(min_length=1)
    judge_status: Literal["reviewed", "unavailable"]
    judge_model: str
    warnings: list[str]

    @model_validator(mode="after")
    def validate_relationships(self) -> "ComparisonResponse":
        by_id = {candidate.id: candidate for candidate in self.candidates}
        if len(by_id) != len(self.candidates):
            raise ValueError("Candidate IDs must be unique")
        if self.selected_candidate_id not in by_id:
            raise ValueError("Selected candidate must exist")
        if self.post != by_id[self.selected_candidate_id].post:
            raise ValueError("Selected post must match its candidate")
        if self.recommended_candidate_id is not None and self.recommended_candidate_id not in by_id:
            raise ValueError("Recommended candidate must exist")
        reviewed = self.judge_status == "reviewed"
        if reviewed != (self.recommended_candidate_id is not None):
            raise ValueError("Judge status must agree with recommendation")
        for candidate in self.candidates:
            if not reviewed:
                if candidate.review is not None or candidate.overall_score is not None:
                    raise ValueError("Unavailable judging must retain unranked drafts")
                continue
            if candidate.review is None or candidate.overall_score is None:
                raise ValueError("Reviewed candidates require review and score")
            if candidate.review.candidate_id != candidate.id:
                raise ValueError("Review must reference its own candidate")
            if candidate.overall_score != candidate.review.scores.overall():
                raise ValueError("Overall score must match deterministic calculation")
        return self


class GenerationResponse(ComparisonResponse):
    # Older clients validate comparisons with extra="forbid".
    knowledge: KnowledgeApplication = Field(
        default=KnowledgeApplication(requested=False, outcome="disabled"),
        exclude_if=lambda value: not value.requested,
    )
