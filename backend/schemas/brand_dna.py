"""Closed, immutable contracts for local writing preferences."""
from typing import Annotated, Literal
from unicodedata import normalize
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_serializer, model_validator

# PostgreSQL text and JSONB reject embedded NUL characters.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00]+$")]
Background = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$")]
Expression = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^\x00]+$")]
Version = Annotated[int, Field(strict=True, ge=1, le=9223372036854775807)]
Position = Annotated[int, Field(strict=True, ge=1, le=5)]
Choice = Literal["first_person", "ending"]
Shape = Literal["short", "varied", "longer"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


def phrase_key(value: str) -> str:
    return " ".join(normalize("NFKC", value).casefold().split())


class Preferences(Contract):
    tone: Literal["direct", "conversational", "formal"] | None = None
    post_length: Literal["short", "medium", "long"] | None = None
    sentence: Shape | None = None
    paragraph: Shape | None = None
    detail: Literal["overview", "balanced", "technical"] | None = None
    first_person: Literal["avoid", "occasional", "frequent"] | None = None
    narrative: Literal["story", "explanation"] | None = None
    emoji: Literal["avoid", "sparing"] | None = None
    hashtags: Literal["avoid", "sparing"] | None = None
    opening: Literal["statement", "question", "anecdote"] | None = None
    ending: Literal["statement", "question", "reflective"] | None = None
    preferred: tuple[Expression, ...] | None = Field(None, max_length=5)
    avoided: tuple[Expression, ...] | None = Field(None, max_length=5)

    @model_validator(mode="after")
    def check_expressions(self):
        phrases = (*(self.preferred or ()), *(self.avoided or ()))
        if len(set(map(phrase_key, phrases))) != len(phrases):
            raise ValueError("Duplicate or conflicting expressions.")
        if len(self.model_dump_json(exclude_none=True)) > 1200:
            raise ValueError("Writing preferences exceed 1,200 characters.")
        return self


class Onboarding(Contract):
    role: Background | None = None
    industry: Background | None = None
    goals: tuple[Background, ...] = Field((), max_length=5)
    audience: Background | None = None
    pillars: tuple[Background, ...] = Field((), max_length=5)


class Observation(Contract):
    metric: Literal["first_person", "closing_question"]
    support: Position
    eligible: Position
    samples: tuple[Position, ...] = Field(max_length=5)

    @model_validator(mode="after")
    def check_counts(self):
        if not (len(set(self.samples)) == len(self.samples) == self.support <= self.eligible):
            raise ValueError("Invalid evidence counts.")
        return self


class Suggestion(Contract):
    field: Choice
    value: Literal["occasional", "question"]
    evidence: Observation

    @model_validator(mode="after")
    def check_rule(self):
        expected = {"first_person": ("occasional", "first_person"),
                    "ending": ("question", "closing_question")}
        e = self.evidence
        if (self.value, e.metric) != expected[self.field] or e.support < 2 or 4 * e.support < 3 * e.eligible:
            raise ValueError("Unsupported writing suggestion.")
        return self


class BrandSettings(Contract):
    schema_version: Literal[1] = 1
    background: Onboarding | None = None
    explicit: Preferences = Preferences()
    approved: tuple[Suggestion, ...] = Field((), max_length=2)
    edited_evidence: tuple[Observation, ...] = Field((), max_length=2)

    @model_validator(mode="after")
    def check_profile(self):
        if len({e.metric for e in self.edited_evidence}) != len(self.edited_evidence):
            raise ValueError("Duplicate edited evidence.")
        for evidence in self.edited_evidence:
            field = "ending" if evidence.metric == "closing_question" else "first_person"
            if getattr(self.explicit, field) is None:
                raise ValueError("Edited evidence requires an explicit preference.")
        if len({s.field for s in self.approved}) != len(self.approved):
            raise ValueError("Only one approval per preference.")
        return self


class BrandProfile(BrandSettings):
    id: UUID = Field(default_factory=uuid4)
    version: Version = 1
    name: Name
    enabled: bool = Field(False, strict=True)

    @model_validator(mode="after")
    def check_size(self):
        if len(self.model_dump_json(exclude_none=True).encode()) > 4096:
            raise ValueError("Profile exceeds 4 KiB.")
        return self


class Review(Contract):
    profile: BrandProfile
    pending: tuple[Suggestion, ...] = Field((), max_length=2)

    @model_validator(mode="after")
    def unique_fields(self):
        if len({s.field for s in self.pending}) != len(self.pending):
            raise ValueError("Duplicate pending suggestion.")
        return self


class RequestChoices(Contract):
    explicit: Preferences = Preferences()
    detailed_explanation: bool = Field(False, strict=True)


class Grounding(Contract):
    allow_story: bool = Field(True, strict=True)
    allow_first_person: bool = Field(True, strict=True)


class AppliedStyle(Contract):
    schema_version: Literal[1] = 1
    profile_id: UUID
    version: Version
    preferences: Preferences
    style_explicit: bool = Field(True, strict=True)

    @field_serializer("preferences")
    def compact(self, preferences: Preferences):
        return preferences.model_dump(mode="json", exclude_none=True)


class Resolution(Contract):
    effective: Preferences
    snapshot: AppliedStyle | None = None
