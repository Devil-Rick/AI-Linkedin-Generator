"""Explicit local uploads and search. No automatic ingestion or remote fetching."""
from io import BytesIO
from urllib.parse import unquote
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from backend.models.knowledge import documents
from backend.routes.drafts import local_workspace
from backend.schemas.knowledge import MAX_BYTES, MAX_CHARACTERS
from backend.services import knowledge
from backend.schemas.knowledge import KnowledgeApplication
from backend.services.historical_knowledge import resolve
from backend.services.document_loader import DocumentError, load_file, load_note, validate_title
from backend.services.embeddings import EmbeddingError, InputError


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request):
            try:
                response = await handler(request)
            except knowledge.KnowledgeConflict as error:
                raise HTTPException(409, str(error)) from None
            except (DocumentError, InputError) as error:
                raise HTTPException(422, str(error)) from None
            except EmbeddingError:
                raise HTTPException(503, "Local embedding service unavailable. Try again shortly.") from None
            except (sa.exc.SQLAlchemyError, MemoryError):
                raise HTTPException(503, "Local knowledge service unavailable.") from None
            except ValueError:
                raise HTTPException(422, "Invalid knowledge input.") from None
            response.headers["Cache-Control"] = "no-store"
            return response

        return handle


router = APIRouter(prefix="/knowledge", tags=["knowledge"], route_class=PrivateRoute,
                   dependencies=[Depends(local_workspace)])


@router.post("/references")
def reference_previews(data: KnowledgeApplication, request: Request):
    _, rows = resolve(request.app.state.sessions, data)
    return rows


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, strict=True, ge=1, le=10)
    document_ids: list[UUID] | None = Field(default=None, max_length=100)
    min_similarity: float | None = Field(default=None, ge=-1, le=1, strict=True)


@router.post("/documents")
async def ingest(request: Request, response: Response):
    if request.headers.get("x-knowledge-authorized") != "1":
        raise HTTPException(403, "Confirm permission to process this source.")
    filename = request.headers.get("x-source-filename")
    title = request.headers.get("x-note-title")
    media = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if bool(filename) == bool(title) or not media or (title and media != "text/plain"):
        raise HTTPException(422, "Provide either a filename or a plain text note title.")
    body = bytearray()
    limit = MAX_BYTES if filename else 4 * MAX_CHARACTERS
    async for part in request.stream():
        if len(body) + len(part) > limit:
            raise HTTPException(413, "Knowledge input exceeds the size limit.")
        body.extend(part)

    def process():
        if filename:
            doc = load_file(unquote(filename, errors="strict"), BytesIO(body), media)
            if label := request.headers.get("x-document-title"):
                doc = doc.model_copy(update={"title": validate_title(unquote(label, errors="strict"))})
        else:
            doc = load_note(unquote(title, errors="strict"), body.decode("utf-8"))
        return knowledge.index_document(request.app.state.sessions, doc)

    metadata, created = await run_in_threadpool(process)
    response.status_code = 201 if created else 200
    return metadata


@router.get("/documents")
def listing(request: Request, offset: int = Query(0, ge=0, le=10000),
            limit: int = Query(20, ge=1, le=50)):
    with request.app.state.sessions() as session:
        rows = session.execute(sa.select(documents).order_by(
            documents.c.created_at.desc(), documents.c.id).offset(offset).limit(limit))
        return [dict(row) for row in rows.mappings()]


@router.get("/documents/{document_id}")
def detail(request: Request, document_id: UUID):
    with request.app.state.sessions() as session:
        row = session.execute(sa.select(documents).where(
            documents.c.id == document_id)).mappings().one_or_none()
        if row is None:
            raise HTTPException(404, "Document not found.")
        return dict(row)


@router.delete("/documents/{document_id}", status_code=204)
def remove(request: Request, document_id: UUID):
    if not knowledge.delete_document(request.app.state.sessions, document_id):
        raise HTTPException(404, "Document not found.")
    return Response(status_code=204)


@router.post("/search")
def search(request: Request, body: SearchRequest):
    return knowledge.search(request.app.state.sessions, **body.model_dump())
