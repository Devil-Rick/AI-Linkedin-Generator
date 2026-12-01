from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1, max_length=1500)]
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
    candidate_id: str = Field(min_length=1, max_length=40)
    scores: Scores
    rationale: Text
    improvements: list[Text] = Field(min_length=1, max_length=5)
    concerns: list[Text] = Field(max_length=5)

class JudgeOutput(StrictModel):
    reviews: list[CandidateReview] = Field(min_length=1, max_length=2)

class Candidate(StrictModel):
    id: str
    provider: str
    model: str
    post: str = Field(min_length=1, max_length=12000)
    review: CandidateReview | None = None
    overall_score: float | None = None

class ComparisonResponse(StrictModel):
    post: str
    selected_candidate_id: str
    recommended_candidate_id: str | None
    candidates: list[Candidate]
    judge_status: Literal["reviewed", "unavailable"]
    judge_model: str
    warnings: list[str]
