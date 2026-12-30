"""Extraction results. All offsets index normalized Unicode text, end exclusive."""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_CHARACTERS = 100_000
MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 50
Source = Literal["txt", "md", "pdf", "note"]
Outcome = Literal["disabled", "empty", "no_relevant_context", "applied", "unavailable"]


class PassageReference(BaseModel, frozen=True, extra="forbid"):
    document_id: UUID
    chunk_id: UUID
    title: str = Field(default="", max_length=160)
    source: Source
    ordinal: int = Field(ge=0, le=511)
    page: int | None = Field(ge=1, le=MAX_PAGES)
    headings: tuple[str, ...] = Field(default=(), max_length=6)
    start_offset: int = Field(ge=0, lt=MAX_CHARACTERS)
    end_offset: int = Field(gt=0, le=MAX_CHARACTERS)
    content_sha256: str = Field(pattern="^[0-9a-f]{64}$")


class RetrievalSettings(BaseModel, frozen=True, extra="forbid"):
    model: str = Field(max_length=128)
    revision: str = Field(max_length=40)
    contract: str = Field(max_length=128)
    top_k: int
    minimum: float
    fallback: float
    max_passages: int
    max_wordpieces: int
    max_characters: int


class KnowledgeApplication(BaseModel, frozen=True, extra="forbid"):
    requested: bool
    outcome: Outcome
    references: tuple[PassageReference, ...] = Field(default=(), max_length=3)
    excluded_versions: bool = False
    settings: RetrievalSettings | None = None
    evidence_hash: str = Field(default="", max_length=64)
    brief_hash: str = Field(default="", max_length=64)
    receipt: str = Field(default="", max_length=64)

    @model_validator(mode="after")
    def consistent(self):
        if self.requested != (self.outcome != "disabled") or bool(self.references) != (self.outcome == "applied"):
            raise ValueError("Knowledge outcome disagrees with request or references.")
        return self


class Boundary(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    page: int | None = Field(default=None, ge=1, le=MAX_PAGES)
    heading: str | None = Field(default=None, repr=False)


class ExtractedDocument(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)
    title: str = Field(min_length=1, max_length=160, repr=False)
    filename: str | None = Field(max_length=160, repr=False)
    source: Source
    text: str = Field(min_length=1, max_length=MAX_CHARACTERS, repr=False)
    raw_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    normalized_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    byte_count: int = Field(gt=0, le=MAX_BYTES)
    boundaries: tuple[Boundary, ...]
    warnings: tuple[str, ...] = ()
    extractor: str


class DocumentChunk(BaseModel):
    """Source text only. Heading context is metadata, never a text prefix."""

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)
    document_id: str = Field(pattern="^[a-f0-9]{64}$")
    chunk_id: str = Field(pattern="^[a-f0-9]{64}$")
    strategy_id: str
    index: int = Field(ge=0)
    source: Source
    title: str = Field(repr=False)
    filename: str | None = Field(repr=False)
    page: int | None = Field(ge=1, le=MAX_PAGES)
    headings: tuple[str, ...] = Field(repr=False)
    start: int = Field(ge=0)
    end: int = Field(gt=0, le=MAX_CHARACTERS)
    text: str = Field(min_length=1, max_length=MAX_CHARACTERS, repr=False)
    content_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    token_count: int = Field(gt=0, le=254)
    overlap_tokens: int = Field(ge=0, le=32)
