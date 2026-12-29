"""Structure-aware source slices measured with the pinned MiniLM tokenizer."""
from bisect import bisect_left
from dataclasses import dataclass
from hashlib import sha256
import re
from typing import Iterator

from backend.schemas.knowledge import DocumentChunk, ExtractedDocument
from backend.services.embeddings import MAX_SEQUENCE, encode
from backend.services.minilm_assets import REVISION

MAX_CHUNKS = 512
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")


@dataclass(frozen=True)
class ChunkSettings:
    target: int = 192
    overlap: int = 32

    def __post_init__(self):
        if type(self.target) is not int or type(self.overlap) is not int:
            raise ValueError("Use integer chunk settings.")
        if not 1 <= self.target <= MAX_SEQUENCE - 2 or not 0 <= self.overlap <= min(32, self.target // 3):
            raise ValueError("Invalid target or overlap.")

    @property
    def identity(self) -> str:
        return f"structure-v2:minilm-{REVISION}:{self.target}:{self.overlap}"


def _digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def _fences(text: str) -> Iterator[tuple[int, int]]:
    """Match the loader's ATX Markdown fence convention, including unclosed blocks."""
    marker = None
    offset = 0
    for line in text.split("\n"):
        if marker is None:
            if match := _FENCE.match(line):
                marker, start = match[1], offset
        else:
            stripped = line.rstrip(" \t").lstrip(" ")
            if (len(line) - len(line.lstrip(" ")) <= 3 and len(stripped) >= len(marker)
                    and not stripped.strip(marker[0])):
                yield start, min(len(text), offset + len(line) + 1)
                marker = None
        offset += len(line) + 1
    if marker:
        yield start, len(text)


def _cuts(text: str, markdown: bool, target: int) -> tuple[list[int], list[int]]:
    """Each candidate starts a WordPiece. Higher ranks are preferred split points."""
    cuts, ranks = [], []
    blocks = _fences(text) if markdown else iter(())
    block = next(blocks, None)
    previous = 0
    protected = False
    offsets = encode(text, special=False).offsets
    if not offsets and text.strip():
        raise ValueError("No tokenizable source content.")
    for index, (pos, token_end) in enumerate(offsets):
        gap = text[previous:pos]
        cut = previous + gap.rfind("\n") + 1 if "\n" in gap else pos
        after_block = block is not None and pos >= block[1]
        if after_block:
            block = next(blocks, None)
        if block and block[0] <= pos < block[1]:
            if previous <= block[0]:
                cut = block[0]
                rank = 5
                protected = bisect_left(offsets, (block[1],), lo=index) - index <= target
            elif protected:
                rank = -1
            else:
                rank = 3 if "\n" in gap else int(bool(gap))
        elif after_block:
            rank = 5
        elif gap.count("\n") >= 2:
            rank = 4
        elif previous and text[previous - 1] in ".!?。！？" and gap:
            rank = 3
        elif "\n" in gap:
            rank = 2
        else:
            rank = int(bool(gap))
        cuts.append(cut if cuts else 0)
        ranks.append(rank)
        previous = token_end
    cuts.append(len(text))
    ranks.append(5)
    return cuts, ranks


def _windows(text: str, markdown: bool, settings: ChunkSettings) -> Iterator[tuple[int, int, int, int]]:
    cuts, ranks = _cuts(text, markdown, settings.target)
    total = len(cuts) - 1
    fresh = 0
    prior_start = 0
    while fresh < total:
        start = max(prior_start, fresh - settings.overlap)
        # Never pull a partial protected block into the next passage.
        if ranks[fresh] >= 4 or 5 in ranks[start + 1:fresh]:
            start = fresh
        # At a sentence break repeat only complete sentences. Starting halfway
        # through "No data loss." would turn it into the misleading "data loss."
        minimum_rank = max(1, ranks[fresh])
        while start < fresh and start != 0 and ranks[start] < minimum_rank:
            start += 1
        limit = min(total, start + settings.target)
        if limit == total:
            end = total
        else:
            end = max(range(fresh + 1, limit + 1), key=lambda i: (ranks[i], i))
            if ranks[end] < 0:
                raise ValueError("Unable to retain a fenced block.")
        # A continuation piece may tokenize differently at the start of a slice.
        overlap = len(encode(text[cuts[start]:cuts[fresh]], special=False).ids)
        if overlap > settings.overlap:
            start, overlap = fresh, 0
        size = len(encode(text[cuts[start]:cuts[end]]).ids) - 2
        while size > settings.target and end > fresh + 1:
            end -= 1
            while end > fresh and ranks[end] < 0:
                end -= 1
            if end <= fresh:
                raise ValueError("Cannot safely divide this block.")
            size = len(encode(text[cuts[start]:cuts[end]]).ids) - 2
        if not 0 < size <= settings.target:
            raise ValueError("Cannot safely fit source text.")
        yield cuts[start], cuts[end], size, overlap
        prior_start, fresh = start, end


def chunk_document(document: ExtractedDocument,
                   settings: ChunkSettings = ChunkSettings()) -> tuple[DocumentChunk, ...]:
    """One ordered set of source slices. Fail atomically on gaps or excess chunks."""
    chunks = []
    hierarchy = []
    cursor = 0
    for boundary in document.boundaries:
        left, right = boundary.start, boundary.end
        if not cursor <= left <= right <= len(document.text) or document.text[cursor:left].strip():
            raise ValueError("Invalid source boundaries.")
        cursor = right
        region = document.text[left:right]
        if boundary.heading is not None:
            marker = re.match(r" {0,3}(#{1,6})[ \t]", region)
            if not marker:
                raise ValueError("Invalid heading boundary.")
            level = len(marker[1])
            while hierarchy and hierarchy[-1][0] >= level:
                hierarchy.pop()
            hierarchy.append((level, boundary.heading))
        headings = tuple(label for _, label in hierarchy)
        for begin, stop, size, overlap in _windows(region, document.source == "md", settings):
            if len(chunks) >= MAX_CHUNKS:
                raise ValueError("More than 512 chunks. Split the document and retry.")
            start, end = left + begin, left + stop
            text = document.text[start:end]
            digest = _digest(text)
            identity = (f"{document.raw_sha256}:{document.source}:{settings.identity}:"
                        f"{len(chunks)}:{start}:{end}:{digest}")
            chunks.append(DocumentChunk(
                document_id=document.raw_sha256, chunk_id=_digest(identity),
                strategy_id=settings.identity, index=len(chunks), source=document.source,
                title=document.title, filename=document.filename, page=boundary.page,
                headings=headings, start=start, end=end, text=text, content_sha256=digest,
                token_count=size, overlap_tokens=overlap,
            ))
    if not chunks or document.text[cursor:].strip():
        raise ValueError("Incomplete source boundaries.")
    return tuple(chunks)
