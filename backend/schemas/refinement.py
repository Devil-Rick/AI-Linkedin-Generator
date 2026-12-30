from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.schemas.post_request import PostRequest
from backend.schemas.knowledge import KnowledgeApplication
from backend.schemas.brand_dna import AppliedStyle
from backend.schemas.score_response import CandidateReview
from backend.services.refinement_prompt import DIRECTIONS
from backend.services.writing_quality import Finding

CandidateId = Literal["draft-a", "draft-b"]


class FeedbackSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    editor_text: str = Field(min_length=1, max_length=12000)
    review: CandidateReview


class RefineInput(BaseModel):
    knowledge: KnowledgeApplication | None = None
    applied_style: AppliedStyle | None = None
    personalize: bool = Field(True, strict=True)
    model_config = ConfigDict(extra="forbid")
    brief: PostRequest
    editor: str = Field(min_length=1, max_length=12000)
    candidate_id: CandidateId
    intention: str
    reviewed: FeedbackSnapshot | None = None

    @field_validator("intention")
    @classmethod
    def known_intention(cls, value):
        if value not in DIRECTIONS:
            raise ValueError("Unsupported refinement intention")
        return value

    @field_validator("editor")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Editor text is required")
        return value


class RefineResponse(BaseModel):
    candidate_id: CandidateId
    status: Literal["invalid_request", "preview_available", "no_change", "provider_failure", "invalid_output"]
    preview: str | None
    warnings: tuple[Finding, ...]
