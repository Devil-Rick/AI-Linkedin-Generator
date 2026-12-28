"""Body-only requests for the trusted local workspace."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.core.database import get_session
from backend.routes.drafts import local_workspace
from backend.schemas.brand_api import AnalysisInput, AnalysisResult, DeleteProfile, SaveProfile, ToggleProfile
from backend.schemas.brand_dna import BrandProfile
from backend.services import brand_profiles


def no_store(response: Response):
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/brand-dna", tags=["brand-dna"],
                   dependencies=[Depends(local_workspace), Depends(no_store)])


@router.get("", response_model=BrandProfile | None, response_model_exclude_none=True)
def retrieve(session: Session = Depends(get_session)):
    return brand_profiles.retrieve(session)


@router.post("/analyze", response_model=AnalysisResult, response_model_exclude_none=True)
def analyze(payload: AnalysisInput):
    return brand_profiles.analyze(payload)


@router.put("", response_model=BrandProfile, response_model_exclude_none=True,
            responses={201: {"model": BrandProfile}})
def save(payload: SaveProfile | ToggleProfile, response: Response, session: Session = Depends(get_session)):
    profile = brand_profiles.save(session, payload)
    response.status_code = 201 if payload.id is None else 200
    return profile


@router.delete("", status_code=204)
def reset(payload: DeleteProfile, session: Session = Depends(get_session)):
    brand_profiles.reset(session, payload)
