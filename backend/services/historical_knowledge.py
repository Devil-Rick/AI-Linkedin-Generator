"""Authenticate the server-issued selection and read only its exact indexed rows."""
from hashlib import sha256
import hmac
import json
import secrets

from fastapi import HTTPException
import sqlalchemy as sa

from backend.models.knowledge import chunks, documents
from backend.schemas.knowledge import KnowledgeApplication
from backend.schemas.post_request import PostRequest
from backend.services.knowledge_context import evidence_json

# Single-process local workspace. Saved metadata is reissued from trusted JSONB on read.
_KEY = secrets.token_bytes(32)
MISSING = "Original sources are unavailable or changed. Your draft is unchanged. No replacement was used."


def digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def brief_hash(brief: PostRequest) -> str:
    return digest(json.dumps(brief.model_dump(include=set(PostRequest.model_fields)), sort_keys=True))


def issue(application: KnowledgeApplication) -> KnowledgeApplication:
    data = application.model_dump(mode="json", exclude={"receipt"})
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return application.model_copy(update={"receipt": hmac.digest(_KEY, raw, "sha256").hex()})


def seal_snapshot(application: KnowledgeApplication, brief: PostRequest, evidence: str) -> KnowledgeApplication:
    return issue(application.model_copy(update={"brief_hash": brief_hash(brief), "evidence_hash": digest(evidence)}))


def verify(application: KnowledgeApplication, brief: PostRequest | None = None):
    if (not application.receipt or not hmac.compare_digest(application.receipt.encode(), issue(application).receipt.encode())
            or (brief and application.brief_hash != brief_hash(brief))):
        raise HTTPException(422, "Invalid or expired source references. Copy unsaved text before leaving this tab. "
                                 "If you already saved the draft, reopen it to refresh its references.")


def stored(application: KnowledgeApplication, brief: PostRequest) -> dict:
    verify(application, brief)
    return application.model_dump(mode="json", exclude={
        "receipt": True, "references": {"__all__": {"headings", "title"}},
    })


def resolve(sessions, application: KnowledgeApplication, brief: PostRequest | None = None):
    """Return the original evidence in K1..Kn order. Never embed or substitute."""
    verify(application, brief)
    if not application.references:
        return "", []
    d, c = documents.c, chunks.c
    query = sa.select(c.id.label("chunk_id"), c.document_id, c.ordinal, c.start_offset, c.end_offset,
                      c.content_sha256, c.headings, c.page, c.text, d.title, d.source).select_from(
        chunks.join(documents)).where(c.id.in_([r.chunk_id for r in application.references]))
    try:
        with sessions() as session:
            rows = {r["chunk_id"]: dict(r) for r in session.execute(query).mappings()}
    except (sa.exc.OperationalError, sa.exc.TimeoutError) as exc:
        raise HTTPException(503, MISSING) from exc
    ordered = []
    for ref in application.references:
        row = rows.get(ref.chunk_id)
        identity = ref.model_dump(exclude={"title", "headings"})
        if (not row or any(row[k] != value for k, value in identity.items())
                or digest(row["text"]) != ref.content_sha256):
            raise HTTPException(409, MISSING)
        ordered.append(row)
    evidence = evidence_json(ordered)
    if digest(evidence) != application.evidence_hash:
        raise HTTPException(409, MISSING)
    return evidence, ordered
