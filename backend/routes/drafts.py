import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from backend.core.database import get_session
from backend.schemas.draft import CreateDraft, Detail, Page, RestoreRequest, Revision, RevisionPage, UpdateDraft
from backend.services import drafts

LOCAL_ORIGINS = {"http://localhost:5173", "http://127.0.0.1:5173"}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "backend"}


def local_workspace(request: Request):
    if os.getenv("POSTWAVE_LOCAL_DRAFTS") != "1":
        raise HTTPException(404, "Draft storage is disabled.")
    if request.url.hostname not in LOCAL_HOSTS or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Local workspace required.")
    origin = request.headers.get("origin")
    if origin is not None and origin not in LOCAL_ORIGINS:
        raise HTTPException(403, "Local workspace required.")


router = APIRouter(prefix="/drafts", tags=["drafts"], dependencies=[Depends(local_workspace)])


@router.post("", response_model=Detail, status_code=201, responses={200: {"model": Detail}})
def create(payload: CreateDraft, response: Response, session: Session = Depends(get_session)):
    result, created = drafts.create(session, payload)
    response.status_code = 201 if created else 200
    return result


@router.get("", response_model=Page)
def listing(q: str = Query("", max_length=160), offset: int = Query(0, ge=0, le=10000),
            limit: int = Query(20, ge=1, le=50), session: Session = Depends(get_session)):
    return drafts.listing(session, q, offset, limit)


@router.get("/{draft_id}", response_model=Detail)
def retrieve(draft_id: UUID, session: Session = Depends(get_session)):
    return drafts.retrieve(session, draft_id)


@router.patch("/{draft_id}", response_model=Detail)
def change(draft_id: UUID, payload: UpdateDraft, session: Session = Depends(get_session)):
    return drafts.change(session, draft_id, payload)


@router.delete("/{draft_id}", status_code=204)
def remove(draft_id: UUID, expected_version: int = Query(..., ge=1, le=9223372036854775807),
           session: Session = Depends(get_session)):
    drafts.remove(session, draft_id, expected_version)
    return Response(status_code=204)


@router.get("/{draft_id}/revisions", response_model=RevisionPage)
def history(draft_id: UUID, offset: int = Query(0, ge=0, le=1000000),
            limit: int = Query(10, ge=1, le=50), session: Session = Depends(get_session)):
    return drafts.history(session, draft_id, offset, limit)


@router.get("/{draft_id}/revisions/{revision_id}", response_model=Revision)
def inspect_revision(draft_id: UUID, revision_id: UUID, session: Session = Depends(get_session)):
    return drafts.inspect_revision(session, draft_id, revision_id)


@router.post("/{draft_id}/revisions/{revision_id}/restore", response_model=Detail)
def restore(draft_id: UUID, revision_id: UUID, payload: RestoreRequest, session: Session = Depends(get_session)):
    return drafts.restore(session, draft_id, revision_id, payload.expected_version)
