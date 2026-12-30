"""Synchronous context selection for a worker. No prompt or provider work."""
from dataclasses import dataclass, field, replace
import json
import re
from uuid import UUID

from sqlalchemy.exc import OperationalError, TimeoutError as PoolTimeout
from sqlalchemy.orm import sessionmaker

from backend.schemas.knowledge import KnowledgeApplication, Outcome, PassageReference, RetrievalSettings
from backend.schemas.writing_intelligence import WritingIntelligenceProfile
from backend.services import embeddings, knowledge

CANDIDATES = 6
MAX_PASSAGES = 3
MIN_SIMILARITY = 0.40
FALLBACK_SIMILARITY = 0.30
MAX_WORDPIECES = 576
MAX_CHARACTERS = 3000


@dataclass(frozen=True)
class Selection:
    status: Outcome
    passages: tuple[dict, ...] = field(default=(), repr=False)
    evidence: str = field(default="", repr=False)
    wordpieces: int = 0
    shortened_query: bool = False
    excluded_versions: bool = False
    reason: str | None = None


def _fits(text: str) -> bool:
    return len(text) <= 1000 and len(embeddings.encode(text).ids) <= embeddings.MAX_SEQUENCE


def build_query(brief: str, profile: WritingIntelligenceProfile | None = None) -> str | None:
    """Keep a contiguous, verbatim window. Never splice unrelated clauses."""
    if not brief.strip() or len(brief) > 5000:
        return None
    if _fits(brief):
        return brief

    # Conservative boundaries avoid decimals, dotted identifiers and line wraps.
    starts = [0] + [m.end() for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z0-9])", brief)]
    if profile and profile.source == brief and profile.status == "analyzed":
        # Respect the existing tokenizer's abbreviations (Dr., e.g., U.S.).
        boundaries = {s.start for s in profile.sentences}
        starts = [i for i in starts if not i or i in boundaries]
        topics = [t.start for t in [profile.primary_topic, *profile.secondary_topics] if t]
        tech = [e.evidence.start for e in profile.entities if e.kind == "technology"]
    else:
        topics, tech = [], []
    ends = starts[1:] + [len(brief)]

    def priority(i: int):
        sentence = brief[starts[i]:ends[i]]
        qualified = re.search(r"\b(not|never|no|still|may|might|could|uncertain|unresolved|"
                              r"reported|said|failed|cannot|yet)\b|n['’]t\b", sentence, re.I)
        return (bool(qualified), any(starts[i] <= p < ends[i] for p in tech),
                any(starts[i] <= p < ends[i] for p in topics), i)

    left = right = max(range(len(starts)), key=priority)
    query = brief[starts[left]:ends[right]].strip()
    if not _fits(query):
        return None
    # Grow around the anchor, alternating sides to keep surrounding qualifiers.
    while left or right + 1 < len(starts):
        expanded = False
        for before in (True, False):
            a, b = (left - 1, right) if before else (left, right + 1)
            if a >= 0 and b < len(starts):
                candidate = brief[starts[a]:ends[b]].strip()
                if _fits(candidate):
                    left, right, query = a, b, candidate
                    expanded = True
        if not expanded:
            break
    return query


def _overlaps(a: dict, b: dict) -> bool:
    if a["content_sha256"] == b["content_sha256"]:
        return True
    if a["document_id"] == b["document_id"]:
        shared = min(a["end_offset"], b["end_offset"]) - max(a["start_offset"], b["start_offset"])
        if shared >= 0.6 * min(len(a["text"]), len(b["text"])):
            return True

    def phrases(text: str):
        words = text.casefold().split()
        width = min(5, len(words))
        return {tuple(words[i:i + width]) for i in range(len(words) - width + 1)}

    x, y = phrases(a["text"]), phrases(b["text"])
    return len(x & y) >= 0.7 * min(len(x), len(y))


def evidence_json(passages: list[dict] | tuple[dict, ...]) -> str:
    references = [{"reference": f"K{i}", "headings": hit["headings"],
                   "page": hit["page"], "text": hit["text"]}
                  for i, hit in enumerate(passages, 1)]
    return json.dumps({"supporting_knowledge": references}, ensure_ascii=False, separators=(",", ":"))


def serialize_evidence(passages: list[dict] | tuple[dict, ...]) -> tuple[str, int] | None:
    """Project only reference fields and measure their exact compact JSON."""
    if not 1 <= len(passages) <= MAX_PASSAGES:
        return None
    candidate = evidence_json(passages)
    if len(candidate) > MAX_CHARACTERS:
        return None
    size = len(embeddings.encode(candidate, special=False).ids)
    return (candidate, size) if size <= MAX_WORDPIECES else None


def pack(hits: list[dict], minimum: float, fallback: float | None = None) -> Selection:
    """Rank order comes from pgvector. Measure the entire serialized evidence object."""
    if fallback is not None and hits and hits[0]["similarity"] < minimum:
        hits = hits[:1]
        minimum = fallback
    selected = []
    evidence, count = "", 0
    for hit in hits:
        if hit["similarity"] < minimum or any(_overlaps(hit, old) for old in selected):
            continue
        measured = serialize_evidence([*selected, hit])
        if measured is None:
            continue
        selected.append(hit)
        evidence, count = measured
        if len(selected) == MAX_PASSAGES:
            break
    return Selection("applied" if selected else "no_relevant_context",
                     tuple(selected), evidence, count)


def select_context(sessions: sessionmaker, brief: str, *, enabled: bool = False,
                   document_ids: list[UUID] | None = None,
                   profile: WritingIntelligenceProfile | None = None,
                   minimum: float = MIN_SIMILARITY,
                   fallback: float | None = FALLBACK_SIMILARITY) -> Selection:
    if not enabled:
        return Selection("disabled")
    if document_ids == []:
        return Selection("empty")
    if type(minimum) not in (float, int) or not -1 <= minimum <= 1:
        raise ValueError("Invalid similarity threshold.")
    if fallback is not None and (type(fallback) not in (float, int) or not -1 <= fallback <= minimum):
        raise ValueError("Fallback must not exceed the primary similarity threshold.")
    try:
        query = build_query(brief, profile)
        if not query:
            return Selection("unavailable", reason="no_safe_query")
        result = knowledge.search_candidates(sessions, query, top_k=CANDIDATES,
                                             document_ids=document_ids, strict=False)
        if result.empty:
            return Selection("empty")
        return replace(pack(result.hits, minimum, fallback), shortened_query=query != brief,
                       excluded_versions=result.excluded_versions)
    except knowledge.KnowledgeConflict:
        return Selection("unavailable", reason="incompatible_revision")
    except (embeddings.EmbeddingError, embeddings.InputError, OperationalError, PoolTimeout):
        return Selection("unavailable", reason="retrieval_failed")


@dataclass(frozen=True)
class KnowledgeScope:
    sessions: sessionmaker | None
    document_ids: tuple[UUID, ...] | None


@dataclass(frozen=True)
class KnowledgeSnapshot:
    application: KnowledgeApplication
    evidence: str = field(repr=False)


def validated_evidence(selection: Selection) -> str:
    measured = serialize_evidence(selection.passages)
    if measured is None or measured != (selection.evidence, selection.wordpieces):
        raise ValueError("Invalid or changed evidence snapshot.")
    return selection.evidence


def retrieve_snapshot(scope: KnowledgeScope, source: str,
                      profile: WritingIntelligenceProfile | None) -> KnowledgeSnapshot:
    if scope.sessions is None:
        selection = Selection("unavailable")
    else:
        ids = None if scope.document_ids is None else list(scope.document_ids)
        selection = select_context(scope.sessions, source, enabled=True, document_ids=ids, profile=profile)
    evidence = ""
    if selection.status == "applied":
        try:
            evidence = validated_evidence(selection)
        except (embeddings.EmbeddingError, embeddings.InputError):
            selection = Selection("unavailable")
    references = tuple(PassageReference.model_validate({k: row[k] for k in PassageReference.model_fields})
                       for row in selection.passages)
    settings = RetrievalSettings(model=knowledge.MODEL, revision=knowledge.REVISION, contract=knowledge.CONTRACT,
                                 top_k=CANDIDATES, minimum=MIN_SIMILARITY, fallback=FALLBACK_SIMILARITY,
                                 max_passages=MAX_PASSAGES, max_wordpieces=MAX_WORDPIECES,
                                 max_characters=MAX_CHARACTERS)
    application = KnowledgeApplication(requested=True, outcome=selection.status,
                                       references=references, excluded_versions=selection.excluded_versions,
                                       settings=settings)
    return KnowledgeSnapshot(application, evidence)
