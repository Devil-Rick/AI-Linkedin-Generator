"""Standalone Linux child. Only bounded JSON text or a fixed exit code leaves it."""
import json
import logging
import os
import resource
import sys


def limit_resources() -> None:
    for kind, cap in (
        (resource.RLIMIT_AS, 256 * 1024**2),
        (resource.RLIMIT_CPU, 10),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_FSIZE, 0),
    ):
        resource.setrlimit(kind, (cap, cap))


def extract() -> int:
    if os.geteuid() == 0:
        return 6
    limit_resources()
    logging.disable(logging.CRITICAL)
    from io import BytesIO

    from pypdf import PdfReader
    from pypdf.errors import LimitReachedError

    byte_limit, page_limit, remaining = map(int, sys.argv[1:])
    data = sys.stdin.buffer.read(byte_limit + 1)
    if len(data) > byte_limit:
        return 4
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            return 2
        if len(reader.pages) > page_limit:
            return 3

        pages = []
        for page in reader.pages:
            text = page.extract_text()
            remaining -= len(text) + (2 if pages else 0)
            if remaining < 0:
                return 4
            pages.append(text)
        sys.stdout.buffer.write(json.dumps(pages, ensure_ascii=True).encode("ascii"))
        return 0
    except (LimitReachedError, MemoryError, RecursionError):
        return 5
    except Exception:
        return 1


if __name__ == "__main__":
    try:
        sys.exit(extract())
    except MemoryError:
        sys.exit(5)
    except Exception:
        sys.exit(6)
