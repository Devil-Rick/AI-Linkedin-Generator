"""Local draft API contracts. Historical reviews are client-supplied snapshots."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from backend.schemas.post_request import PostRequest
from backend.schemas.knowledge import KnowledgeApplication
from backend.schemas.score_response import Candidate, CandidateReview, ComparisonResponse

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Editor = Annotated[str, StringConstraints(min_length=1, max_length=12000, strip_whitespace=False)]
Slot = Annotated[str, StringConstraints(min_length=1, max_length=40)]
Label = Annotated[str, StringConstraints(min_length=1, max_length=256)]
Version = Annotated[int, Field(strict=True, ge=1, le=9223372036854775807)]
Status = Literal["reviewed", "unavailable"]
ReviewState = Literal["reviewed", "unavailable", "stale", "unreviewed"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Form(Contract):
    learning_text: str = Field(max_length=5000)
    audience: str = Field(max_length=120)
    style: Literal["Practical", "Storytelling", "Thought leadership", "Conversational"]


class SavedCandidate(Candidate):
    id: Slot
    post: Editor
    provider: Label
    model: Label


class Comparison(ComparisonResponse):
    knowledge: KnowledgeApplication | None = Field(None, exclude_if=lambda value: value is None)
    post: Editor
    candidates: list[SavedCandidate] = Field(min_length=1, max_length=2)
    judge_model: Label
    warnings: list[Annotated[str, Field(max_length=1500)]] = Field(max_length=16)


class Review(Contract):
    reviewed_text: Editor
    reviewed_brief: PostRequest
    judge_model: Label
    status: Status
    feedback: CandidateReview | None = None

    @model_validator(mode="after")
    def consistent(self):
        if (self.status == "reviewed") != (self.feedback is not None):
            raise ValueError("Review status and feedback disagree")
        return self


class CreateDraft(Contract):
    create_key: UUID
    title: Title
    form: Form
    editor_text: Editor
    generation_brief: PostRequest | None = None
    comparison: Comparison | None = None
    selected_slot: Slot | None = None
    review: Review | None = None

    @model_validator(mode="after")
    def validate_generation(self):
        if bool(self.comparison) != bool(self.generation_brief):
            raise ValueError("Provide comparison and original brief together")
        slots = {c.id for c in self.comparison.candidates} if self.comparison else set()
        if self.selected_slot is not None and self.selected_slot not in slots:
            raise ValueError("Unknown selected candidate")
        return self


class UpdateDraft(Contract):
    expected_version: Version
    title: Title | None = None
    form: Form | None = None
    editor_text: Editor | None = None
    selected_slot: Slot | None = None
    review: Review | None = None
    origin: Literal["edit", "refinement"] = "edit"

    @model_validator(mode="after")
    def reject_nulls(self):
        if any(getattr(self, k) is None for k in self.model_fields_set - {"selected_slot"}):
            raise ValueError("Unexpected null field")
        return self


class Revision(Contract):
    number: int
    origin: str
    editor_text: str
    form: Form
    selected_slot: str | None
    created_at: datetime


class Detail(Contract):
    id: UUID
    title: str
    form: Form
    editor_text: str
    generation_brief: PostRequest | None
    comparison: Comparison | None
    selected_slot: str | None
    current_review: Review | None
    latest_manual_review: Review | None
    review_state: ReviewState
    latest_revision: Revision
    version: int
    created_at: datetime
    updated_at: datetime


class Summary(Contract):
    id: UUID
    title: str
    preview: str
    updated_at: datetime
    review_state: ReviewState
    version: int


class Page(Contract):
    items: list[Summary]
    offset: int
    limit: int
    has_more: bool



class RestoreRequest(Contract):
    expected_version: Version


class RevisionInfo(Contract):
    id: UUID
    number: int
    origin: str
    created_at: datetime


class RevisionPage(Contract):
    items: list[RevisionInfo]
    current_number: int
    has_more: bool
