"""Public generation event shapes; only terminal success carries writing content."""
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from backend.schemas.score_response import ComparisonResponse, StrictModel
from backend.workflows.generation.state import CandidateId


class Envelope(StrictModel):
    request_id: str = Field(min_length=1)
    seq: int = Field(ge=1, strict=True)


class Stage(Envelope):
    type: Literal["preparation_started", "preparation_completed",
                  "evaluation_started", "evaluation_completed", "evaluation_unavailable"]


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
    response: ComparisonResponse


class Failed(Envelope):
    type: Literal["workflow_failed"] = "workflow_failed"
    category: Literal["configuration", "generation", "internal"]


Progress = Annotated[Stage | Writer | WriterFailed, Field(discriminator="type")]
progress_adapter = TypeAdapter(Progress)
GenerationEvent = Annotated[Stage | Writer | WriterFailed | Started | Completed | Failed,
                            Field(discriminator="type")]
