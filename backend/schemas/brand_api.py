"""Local profile replacement and temporary analysis contracts."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from backend.schemas.brand_dna import BrandSettings, Contract, Name, Suggestion, Version
from backend.schemas.writing_intelligence import LinguisticFeatures, Span


class Feedback(Contract):
    suggestion: Suggestion
    action: Literal["accept", "modify"]
    value: Literal["avoid", "occasional", "frequent", "question", "statement", "reflective"] | None = None

    @model_validator(mode="after")
    def check_action(self):
        if (self.action == "modify") != (self.value is not None):
            raise ValueError("Only modification requires a replacement.")
        return self


class SaveProfile(Contract):
    id: UUID | None = None
    expected_version: Annotated[int, Field(strict=True, ge=0, le=9223372036854775807)]
    name: Name
    enabled: bool = Field(strict=True)
    settings: BrandSettings
    feedback: tuple[Feedback, ...] = Field((), max_length=2)

    @model_validator(mode="after")
    def check_target(self):
        if (self.id is None) != (self.expected_version == 0):
            raise ValueError("Creation requires version zero and no id.")
        if len({f.suggestion.field for f in self.feedback}) != len(self.feedback):
            raise ValueError("Duplicate decision.")
        return self


class DeleteProfile(Contract):
    id: UUID
    expected_version: Version


class ToggleProfile(DeleteProfile):
    enabled: bool = Field(strict=True)


class AnalysisInput(Contract):
    permission: bool = Field(strict=True)
    samples: list[Annotated[str, Field(max_length=5000)]] = Field(max_length=5)

    @model_validator(mode="after")
    def check_samples(self):
        if not self.permission or sum(map(len, self.samples)) > 15000:
            raise ValueError("Permission or length check failed.")
        return self


class Measurements(LinguisticFeatures):
    paragraph_words: list[int]
    paragraph_word_sd: float
    hashtags: int
    list_lines: int
    nonblank_lines: int
    opening_question: bool
    closing_question: bool
    technical_terms: list[Span]
    repeated_openings: list[list[Span]]
    per_100_words: dict[str, float]


class SampleResult(Contract):
    sample: int
    status: Literal["empty", "duplicate", "too_short", "no_words", "eligible"]
    duplicate_of: int | None = None
    metrics: Measurements | None = None


class Summary(Contract):
    median: float
    min: float
    max: float
    spread: float
    count: int


class Pattern(Contract):
    support: int
    eligible: int
    samples: list[int]
    mixed: bool


class Aggregate(Contract):
    numeric: dict[str, Summary] = Field(default_factory=dict)
    patterns: dict[str, Pattern] = Field(default_factory=dict)


class AnalysisResult(Contract):
    status: Literal["ready", "insufficient_evidence"]
    reason: str | None
    samples: list[SampleResult]
    eligible_count: int
    aggregate: Aggregate
    suggestions: tuple[Suggestion, ...]
    explanations: dict[Literal["first_person", "ending"], str]
    limitations: tuple[str, ...]
