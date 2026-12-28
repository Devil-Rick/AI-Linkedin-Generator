"""Local profile transaction boundary and temporary analysis."""
from contextlib import contextmanager
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.models.brand_dna import BrandDNA
from backend.repositories import brand_dna as repo
from backend.schemas.brand_api import AnalysisInput, AnalysisResult, DeleteProfile, SaveProfile, ToggleProfile
from backend.schemas.brand_dna import BrandProfile, BrandSettings, Review
from backend.services.brand_dna import accept, modify, project_suggestions
from backend.services.writing_style import analyze_samples


def analyze(payload: AnalysisInput) -> AnalysisResult:
    result = analyze_samples(payload.samples)
    result["explanations"] = {s["field"]: s["explanation"] for s in result["suggestions"]}
    result["suggestions"] = project_suggestions(result)
    return AnalysisResult(**result, limitations=(
        "English word lists and sentence boundaries are approximate.",
        "Patterns may reflect topic or sample selection. Confirm each preference.",
        "Eligibility and support thresholds are provisional, not confidence scores.",
    ))


@contextmanager
def transaction(session: Session):
    try:
        with session.begin():
            yield
    except (SQLAlchemyError, ValidationError, UnicodeError):
        raise HTTPException(503, "Brand DNA storage is unavailable.") from None


def _read(row: BrandDNA) -> BrandProfile:
    settings = BrandSettings.model_validate(row.settings)
    return BrandProfile(id=row.id, version=row.version, name=row.name,
                        enabled=row.enabled, **settings.model_dump())


def retrieve(session: Session) -> BrandProfile | None:
    with transaction(session):
        row = repo.get(session)
        return _read(row) if row is not None else None


def _prepare(payload: SaveProfile) -> BrandProfile:
    profile = BrandProfile(id=payload.id or uuid4(), version=payload.expected_version + 1,
                           name=payload.name, enabled=payload.enabled, **payload.settings.model_dump())
    review = Review(profile=profile, pending=tuple(f.suggestion for f in payload.feedback))
    for decision in payload.feedback:
        field = decision.suggestion.field
        if decision.action == "accept":
            review = accept(review, field)
        else:
            review = modify(review, field, decision.value)
    return review.profile


def _save_values(payload: SaveProfile) -> tuple[UUID, dict]:
    try:
        profile = _prepare(payload)
        settings = profile.model_dump(mode="json", include=set(BrandSettings.model_fields),
                                      exclude_none=True)
    except ValueError:
        raise HTTPException(422, "Invalid Brand DNA settings.") from None
    return profile.id, dict(name=profile.name, enabled=profile.enabled, settings=settings)


def save(session: Session, payload: SaveProfile | ToggleProfile) -> BrandProfile:
    if isinstance(payload, ToggleProfile):
        profile_id, values = payload.id, {"enabled": payload.enabled}
    else:
        profile_id, values = _save_values(payload)
    with transaction(session):
        if payload.id is None:
            row = repo.create(session, profile_id, values)
        else:
            row = repo.replace(session, payload.id, payload.expected_version, values)
        if row is None:
            raise HTTPException(409, "Profile changed. Reload before saving.")
        return _read(row)


def reset(session: Session, payload: DeleteProfile) -> None:
    with transaction(session):
        if not repo.remove(session, payload.id, payload.expected_version):
            raise HTTPException(409, "Profile changed. Reload before resetting.")
