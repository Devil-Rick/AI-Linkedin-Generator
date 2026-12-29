"""Local, synchronous extraction only. Never open a supplied path or URL."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from threading import BoundedSemaphore
from typing import BinaryIO
import unicodedata

from backend.schemas.knowledge import (
    MAX_BYTES, MAX_CHARACTERS, MAX_PAGES, Boundary, ExtractedDocument, Source,
)

WALL_SECONDS = 15
_PDF_SLOT = BoundedSemaphore(1)
TOO_LONG = "Use at most 100,000 characters including page separators."
RESOURCE = "PDF exceeded the parser budget. Split or simplify the file."
MALFORMED = "Invalid PDF. Export a new text-based PDF."
MIME = {"txt": "text/plain", "md": "text/markdown", "pdf": "application/pdf"}


class DocumentError(ValueError):
    """Only fixed messages are safe to display."""


def _read(stream: BinaryIO) -> bytes:
    data = bytearray()
    while part := stream.read(min(65536, MAX_BYTES + 1 - len(data))):
        data.extend(part)
        if len(data) > MAX_BYTES:
            raise DocumentError("Upload a file of at most 5 MiB.")
    return bytes(data)


def _filename(name: str) -> str:
    leaf = name.replace("\\", "/").split("/")[-1].strip()
    if not leaf or len(leaf) > 160 or any(unicodedata.category(c).startswith("C") for c in leaf):
        raise DocumentError("Use a short, printable filename.")
    leaf = re.sub(r"[^\w. -]", "_", leaf).lstrip(". ")
    if "." not in leaf or not _usable(leaf.rpartition(".")[0]):
        raise DocumentError("Include a filename and extension.")
    return leaf


def _usable(text: str) -> bool:
    return any(unicodedata.category(c)[0] in "LNPS" for c in text)


def _normalize(text: str) -> str:
    if len(text) > MAX_CHARACTERS:
        raise DocumentError(TOO_LONG)
    if any(unicodedata.category(c) in {"Cc", "Cs"} and c not in "\r\n\t" for c in text):
        raise DocumentError("Remove binary or control characters and export UTF-8 text.")
    return text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def _sections(text: str) -> tuple[Boundary, ...]:
    # Track top-level ATX headings outside backtick and tilde fences.
    start = offset = 0
    heading = fence = None
    sections = []
    for line in text.split("\n"):
        marker = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{%d,}" % len(fence) + r"[ \t]*", line):
                fence = None
        elif marker:
            fence = marker[1]
        elif match := re.fullmatch(r" {0,3}#{1,6}[ \t]+(.+)", line):
            if offset > start:
                sections.append(Boundary(start=start, end=offset, heading=heading))
            start, heading = offset, match[1].strip()
        offset += len(line) + 1
    sections.append(Boundary(start=start, end=len(text), heading=heading))
    return tuple(sections)


def _pdf(data: bytes) -> list[str]:
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise DocumentError(MALFORMED)
    command = [
        sys.executable, "-I", "-B", str(Path(__file__).with_name("pdf_worker.py").resolve()),
        str(MAX_BYTES), str(MAX_PAGES), str(MAX_CHARACTERS),
    ]
    if not _PDF_SLOT.acquire(blocking=False):
        raise DocumentError("PDF parser busy. Retry shortly.")
    try:
        result = subprocess.run(
            command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=WALL_SECONDS, env={}, cwd="/",
        )
    except subprocess.TimeoutExpired:
        raise DocumentError(RESOURCE) from None
    except OSError:
        raise DocumentError("PDF worker unavailable. Retry locally.") from None
    finally:
        _PDF_SLOT.release()
    if result.returncode:
        errors = {
            1: MALFORMED, 2: "Export an unencrypted PDF.", 3: "Use at most 50 PDF pages.",
            4: TOO_LONG, 5: RESOURCE, 6: "Check the non-root PDF worker setup.",
        }
        raise DocumentError(errors.get(result.returncode, RESOURCE))
    return json.loads(result.stdout)


def _document(source: Source, filename: str | None, title: str, raw: bytes,
              pages: list[str]) -> ExtractedDocument:
    warnings = []
    boundaries = []
    normalized = []
    offset = 0
    for number, page in enumerate(pages, 1):
        value = _normalize(page)
        if source == "pdf":
            if not _usable(value):
                warnings.append(f"Page {number} has no extractable text. OCR is unavailable.")
            boundaries.append(Boundary(start=offset, end=offset + len(value), page=number))
            offset += len(value) + 2
        normalized.append(value)
    text = "\n\n".join(normalized)
    if not _usable(text):
        if source == "pdf":
            raise DocumentError("No extractable text. Scans need OCR before upload.")
        raise DocumentError("Provide a nonempty text document.")
    if source == "md":
        boundaries = _sections(text)
    elif source != "pdf":
        boundaries = [Boundary(start=0, end=len(text))]
    return ExtractedDocument(
        title=title, filename=filename, source=source, text=text,
        byte_count=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest(),
        normalized_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        boundaries=tuple(boundaries), warnings=tuple(warnings),
        extractor="pypdf-7.4.2" if source == "pdf" else "utf-8",
    )


def load_file(filename: str, stream: BinaryIO, media_type: str | None = None) -> ExtractedDocument:
    name = _filename(filename)
    title, _, source = name.rpartition(".")
    source = source.lower()
    if source not in MIME:
        raise DocumentError("Use .txt, .md or .pdf.")
    if media_type and media_type.partition(";")[0].strip().lower() != MIME[source]:
        raise DocumentError("Match the declared media type to the file extension.")
    data = _read(stream)
    if not data:
        raise DocumentError("Provide a nonempty file.")
    if source == "pdf":
        pages = _pdf(data)
    else:
        # A valid UTF-8 code point requires at most four bytes.
        if len(data) > 4 * MAX_CHARACTERS:
            raise DocumentError(TOO_LONG)
        if data.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"%PDF-"):
            raise DocumentError("Use the .pdf extension for PDF content.")
        try:
            pages = [data.decode("utf-8")]
        except UnicodeDecodeError:
            raise DocumentError("Save the document as UTF-8.") from None
    return _document(source, name, title, data, pages)


def validate_title(title: str) -> str:
    if len(title) > 160 or not _usable(title) or any(
        unicodedata.category(c).startswith("C") for c in title
    ):
        raise DocumentError("Supply a printable title of 1–160 characters.")
    return title.strip()


def load_note(title: str, text: str) -> ExtractedDocument:
    title = validate_title(title)
    if len(text) > MAX_CHARACTERS:
        raise DocumentError(TOO_LONG)
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        raise DocumentError("Paste valid Unicode text.") from None
    return _document("note", None, title, data, [text])
