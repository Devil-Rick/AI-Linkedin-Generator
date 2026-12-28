from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates

from backend.schemas.post_request import PostRequest
from backend.schemas.score_response import CandidateReview


class Base(DeclarativeBase):
    pass


class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 160", name="ck_draft_title"),
        CheckConstraint("length(editor_text) BETWEEN 1 AND 12000", name="ck_draft_text"),
        CheckConstraint("version > 0", name="ck_draft_version"),
        ForeignKeyConstraint(["id", "selected_slot"], ["draft_candidates.draft_id", "draft_candidates.slot"],
                             name="fk_draft_selection", use_alter=True, deferrable=True, initially="DEFERRED"),
        Index("ix_drafts_modified", "updated_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    create_key: Mapped[UUID] = mapped_column(unique=True)
    initial_payload_digest: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(160))
    current_source: Mapped[str] = mapped_column(String(5000))
    audience: Mapped[str] = mapped_column(String(120))
    style: Mapped[str] = mapped_column(String(40))
    editor_text: Mapped[str] = mapped_column(Text)
    generation_brief: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    comparison_meta: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    selected_slot: Mapped[str | None] = mapped_column(String(40))
    version: Mapped[int] = mapped_column(BigInteger, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    candidates: Mapped[list["DraftCandidate"]] = relationship(
        back_populates="draft", foreign_keys="DraftCandidate.draft_id", passive_deletes="all",
    )
    revisions: Mapped[list["DraftRevision"]] = relationship(
        back_populates="draft", foreign_keys="DraftRevision.draft_id", passive_deletes="all",
    )
    reviews: Mapped[list["DraftReview"]] = relationship(
        back_populates="draft", foreign_keys="DraftReview.draft_id", passive_deletes="all",
    )

    @validates("generation_brief")
    def validate_brief(self, key, value):
        return PostRequest.model_validate(value).model_dump() if value is not None else None


class DraftCandidate(Base):
    __tablename__ = "draft_candidates"
    __table_args__ = (
        UniqueConstraint("draft_id", "slot", name="uq_candidate_slot"),
        UniqueConstraint("draft_id", "ordinal", name="uq_candidate_order"),
        CheckConstraint("ordinal >= 0 AND length(original_text) BETWEEN 1 AND 12000", name="ck_candidate_content"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"))
    draft: Mapped[Draft] = relationship(back_populates="candidates", foreign_keys=[draft_id])
    slot: Mapped[str] = mapped_column(String(40))
    ordinal: Mapped[int]
    provider: Mapped[str]
    model: Mapped[str]
    original_text: Mapped[str] = mapped_column(Text)


class DraftRevision(Base):
    __tablename__ = "draft_revisions"
    __table_args__ = (
        UniqueConstraint("draft_id", "number", name="uq_revision_number"),
        CheckConstraint("number > 0 AND length(editor_text) BETWEEN 1 AND 12000", name="ck_revision_content"),
        CheckConstraint("origin IN ('initial','edit','refinement','restore')", name="ck_revision_origin"),
        ForeignKeyConstraint(["draft_id", "selected_slot"], ["draft_candidates.draft_id", "draft_candidates.slot"]),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"))
    draft: Mapped[Draft] = relationship(back_populates="revisions", foreign_keys=[draft_id])
    number: Mapped[int]
    editor_text: Mapped[str] = mapped_column(Text)
    form_snapshot: Mapped[dict] = mapped_column(JSONB)
    selected_slot: Mapped[str | None] = mapped_column(String(40))
    origin: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DraftReview(Base):
    __tablename__ = "draft_reviews"
    __table_args__ = (
        ForeignKeyConstraint(["draft_id", "revision_number"], ["draft_revisions.draft_id", "draft_revisions.number"]),
        ForeignKeyConstraint(["draft_id", "candidate_slot"], ["draft_candidates.draft_id", "draft_candidates.slot"]),
        CheckConstraint("length(reviewed_text) BETWEEN 1 AND 12000", name="ck_review_text"),
        CheckConstraint("(status = 'reviewed' AND feedback IS NOT NULL AND overall_score IS NOT NULL "
                        "AND overall_score BETWEEN 1 AND 10) OR (status = 'unavailable' AND feedback IS NULL "
                        "AND overall_score IS NULL)", name="ck_review_outcome"),
        Index("ix_reviews_draft_time", "draft_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"))
    draft: Mapped[Draft] = relationship(back_populates="reviews", foreign_keys=[draft_id])
    revision_number: Mapped[int | None]
    candidate_slot: Mapped[str | None] = mapped_column(String(40))
    reviewed_text: Mapped[str] = mapped_column(Text)
    reviewed_brief: Mapped[dict] = mapped_column(JSONB)
    judge_model: Mapped[str]
    status: Mapped[str]
    feedback: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    overall_score: Mapped[float | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @validates("reviewed_brief")
    def validate_brief(self, key, value):
        return PostRequest.model_validate(value).model_dump()

    @validates("feedback")
    def validate_feedback(self, key, value):
        return CandidateReview.model_validate(value).model_dump() if value is not None else None
