"""Synchronous local workspace operations. Pass a session factory, never a live session."""
from dataclasses import dataclass
from math import isfinite
from threading import Lock
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from backend.models.knowledge import chunks, documents
from backend.schemas.knowledge import ExtractedDocument
from backend.services import embeddings
from backend.services.document_chunker import ChunkSettings, chunk_document
from backend.services.minilm_assets import REVISION

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CONTRACT = "onnx-fp32:masked-mean:l2:384:source-only:v1"
MAX_WORKSPACE_CHUNKS = 10_000
# Serialize indexing in this local process. Reads and deletes can proceed independently.
_index_lock = Lock()


class KnowledgeConflict(RuntimeError):
    pass


def _compatible(row) -> None:
    if (row.model, row.model_revision, row.embedding_contract) != (MODEL, REVISION, CONTRACT):
        raise KnowledgeConflict("Incompatible knowledge embeddings. Re-index the source.")


def _existing(session, doc):
    row = session.execute(sa.select(documents).where(
        documents.c.raw_sha256 == doc.raw_sha256)).mappings().one_or_none()
    if row is not None:
        _compatible(row)
        if (row.strategy_id != ChunkSettings().identity or row.source != doc.source
                or row.normalized_sha256 != doc.normalized_sha256):
            raise KnowledgeConflict("Existing source uses a different format or processing version.")
    return row


def _vectors(values, count):
    import numpy as np

    if (not isinstance(values, np.ndarray) or values.shape != (count, embeddings.WIDTH)
            or values.dtype.kind != "f" or not np.isfinite(values).all()
            or not np.allclose(np.linalg.norm(values, axis=1), 1, atol=1e-5)):
        raise embeddings.EmbeddingError("Invalid knowledge vectors.")
    return [str(row.tolist()) for row in values]


def index_document(sessions: sessionmaker, doc: ExtractedDocument):
    """Return metadata and whether this call created the document."""
    with _index_lock:
        with sessions() as session:
            existing = _existing(session, doc)
            if existing is not None:
                return dict(existing), False

        passages = chunk_document(doc)
        document_id = uuid4()
        records = []
        for offset in range(0, len(passages), embeddings.MAX_BATCH):
            batch = passages[offset:offset + embeddings.MAX_BATCH]
            vectors = _vectors(embeddings.embed_batch([p.text for p in batch]), len(batch))
            for p, vector in zip(batch, vectors, strict=True):
                records.append(dict(
                    id=uuid4(), document_id=document_id, ordinal=p.index, text=p.text,
                    headings=list(p.headings), page=p.page, start_offset=p.start, end_offset=p.end,
                    token_count=p.token_count, content_sha256=p.content_sha256, embedding=vector,
                ))

        with sessions.begin() as session:
            # Coordinate the capacity check and duplicate recheck across processes.
            session.execute(sa.text("SELECT pg_advisory_xact_lock(110004)"))
            existing = _existing(session, doc)
            if existing is not None:
                return dict(existing), False
            used = session.scalar(sa.select(sa.func.count()).select_from(chunks))
            if used + len(records) > MAX_WORKSPACE_CHUNKS:
                raise KnowledgeConflict("Workspace passage limit reached.")
            parent = session.execute(documents.insert().values(
                id=document_id, title=doc.title, filename=doc.filename, source=doc.source,
                raw_sha256=doc.raw_sha256, normalized_sha256=doc.normalized_sha256,
                byte_count=doc.byte_count, extractor=doc.extractor, warnings=list(doc.warnings),
                chunk_count=len(records), model=MODEL, model_revision=REVISION,
                embedding_contract=CONTRACT, strategy_id=passages[0].strategy_id,
            ).returning(*documents.c)).mappings().one()
            session.execute(chunks.insert(), records)
        return dict(parent), True


def delete_document(sessions: sessionmaker, document_id: UUID) -> bool:
    with sessions.begin() as session:
        deleted = session.scalar(documents.delete().where(
            documents.c.id == document_id).returning(documents.c.id))
        return deleted is not None


SEARCH = sa.text("""
    SELECT d.id AS document_id, d.title, d.filename, d.source,
           c.id AS chunk_id, c.ordinal, c.text, c.headings, c.page,
           c.start_offset, c.end_offset, c.token_count, c.content_sha256,
           1 - (c.embedding <=> CAST(:query AS vector(384))) AS similarity
    FROM knowledge_chunks c JOIN knowledge_documents d ON d.id = c.document_id
    WHERE d.model = :model AND d.model_revision = :revision
      AND d.embedding_contract = :contract
      AND (CAST(:ids AS uuid[]) IS NULL OR d.id = ANY(CAST(:ids AS uuid[])))
    ORDER BY c.embedding <=> CAST(:query AS vector(384)), d.id, c.ordinal
    LIMIT :limit
""")


@dataclass(frozen=True)
class SearchResult:
    hits: list[dict]
    empty: bool = False
    excluded_versions: bool = False


def search(sessions: sessionmaker, query: str, *, top_k: int = 5,
           document_ids: list[UUID] | None = None, min_similarity: float | None = None):
    """An unset threshold returns nearest neighbors without claiming relevance."""
    return search_candidates(sessions, query, top_k=top_k, document_ids=document_ids,
                             min_similarity=min_similarity, strict=True).hits


def search_candidates(sessions: sessionmaker, query: str, *, top_k: int,
                      document_ids: list[UUID] | None, strict: bool,
                      min_similarity: float | None = None) -> SearchResult:
    """Standalone search rejects any mismatch. Selection can exclude stale versions."""
    if (not isinstance(query, str) or not query.strip() or len(query) > 1000
            or type(top_k) is not int or not 1 <= top_k <= 10):
        raise ValueError("Use a nonempty query and top_k between 1 and 10.")
    if document_ids is not None and (
        not isinstance(document_ids, list) or len(document_ids) > 100
        or any(not isinstance(value, UUID) for value in document_ids)
    ):
        raise ValueError("Use up to 100 document IDs.")
    if min_similarity is not None and (
        type(min_similarity) not in (float, int) or not -1 <= min_similarity <= 1
    ):
        raise ValueError("Use a similarity threshold between -1 and 1.")

    columns = documents.c
    contracts = sa.select(columns.model, columns.model_revision, columns.embedding_contract).distinct()
    if document_ids is not None:
        contracts = contracts.where(columns.id.in_(document_ids))
    with sessions() as session:
        versions = session.execute(contracts).all()
    if not versions:
        return SearchResult([], empty=True)
    if strict:
        for version in versions:
            _compatible(version)
    compatible = (MODEL, REVISION, CONTRACT)
    if compatible not in versions:
        raise KnowledgeConflict("No compatible knowledge embeddings.")

    vector = _vectors(embeddings.embed_query(query)[None, :], 1)[0]
    with sessions() as session:
        rows = session.execute(SEARCH, dict(
            query=vector, model=MODEL, revision=REVISION, contract=CONTRACT,
            ids=document_ids, limit=top_k,
        )).mappings().all()
    hits = [dict(row) for row in rows if isfinite(row.similarity)
            and (min_similarity is None or row.similarity >= min_similarity)]
    return SearchResult(hits, excluded_versions=len(versions) > 1)
