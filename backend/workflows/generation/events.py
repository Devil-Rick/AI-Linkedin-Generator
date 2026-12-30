"""Public generation event shapes; only terminal success carries writing content."""
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from backend.schemas.score_response import GenerationResponse, StrictModel
from backend.workflows.generation.state import CandidateId


class Envelope(StrictModel):
    request_id: str = Field(min_length=1)
    seq: int = Field(ge=1, strict=True)


class Stage(Envelope):
    type: Literal["retrieval_started", "preparation_started", "preparation_completed",
                  "evaluation_started", "evaluation_completed", "evaluation_unavailable"]


class RetrievalCompleted(Envelope):
    type: Literal["retrieval_completed"]
    outcome: Literal["empty", "no_relevant_context", "applied", "unavailable"]
    passage_count: int = Field(strict=True, ge=0, le=3)


class Writer(Envelope):
    type: Literal["writer_started", "writer_completed"]
    candidate_id: CandidateId


class WriterFailed(Envelope):
    type: Literal["writer_failed"]
    candidate_id: CandidateId
    category: Literal["configuration", "generation"]


class Started(Envelope):
    type: Literal["workflow_started"] = "workflow_started"


class Completed(Envelope):
    type: Literal["workflow_completed"] = "workflow_completed"
    response: GenerationResponse


class Failed(Envelope):
    type: Literal["workflow_failed"] = "workflow_failed"
    category: Literal["configuration", "generation", "internal"]


Progress = Annotated[Stage | RetrievalCompleted | Writer | WriterFailed, Field(discriminator="type")]
progress_adapter = TypeAdapter(Progress)
GenerationEvent = Annotated[Stage | RetrievalCompleted | Writer | WriterFailed | Started | Completed | Failed,
                            Field(discriminator="type")]
