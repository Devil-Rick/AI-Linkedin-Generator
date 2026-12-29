"""Offline chunk verification. Run directly as a module for synthetic output."""
from hashlib import sha256
from io import BytesIO
import unittest

from backend.services.document_chunker import ChunkSettings, chunk_document
from backend.services.document_loader import load_file, load_note
from tests.backend.test_document_loader import pdf

GUIDE = "# API\n- Log ids\n## Retry\n- No retry\n```python\n# private\nsend(job_id)\n```\n"
LONG = "We cut lock time. No data loss. We kept logs. May was slow. No SLA claim."


def examples():
    yield load_note("Pilot", "May: 12% ↓ in staging."), ChunkSettings()
    yield load_file("api.md", BytesIO(GUIDE.encode())), ChunkSettings()
    yield load_file("test.pdf", BytesIO(pdf("Stage one", "", "No launch"))), ChunkSettings()
    for overlap in (0, 4):
        yield load_note("Locks", LONG), ChunkSettings(12, overlap)


class ChunkTests(unittest.TestCase):
    def verify(self, doc, settings=ChunkSettings()):
        chunks = chunk_document(doc, settings)
        self.assertEqual(chunks, chunk_document(doc, settings))
        self.assertEqual(len({c.chunk_id for c in chunks}), len(chunks))
        cursor = 0
        for i, c in enumerate(chunks):
            self.assertEqual(i, c.index)
            self.assertEqual(c.text, doc.text[c.start:c.end])
            self.assertEqual(c.content_sha256, sha256(c.text.encode()).hexdigest())
            self.assertTrue(c.text.strip())
            self.assertGreater(c.end, cursor)
            self.assertFalse(doc.text[cursor:c.start].strip())
            self.assertLessEqual(c.token_count, settings.target)
            self.assertLessEqual(c.overlap_tokens, settings.overlap)
            self.assertEqual(c.start < cursor, bool(c.overlap_tokens))
            cursor = c.end
        self.assertFalse(doc.text[cursor:].strip())
        return chunks

    def test_formats(self):
        short, guide, report, plain, shared = [self.verify(*args) for args in examples()]
        self.assertEqual(len(short), 1)
        self.assertEqual(short[0].end, len(short[0].text))
        self.assertEqual([c.headings for c in guide], [("API",), ("API", "Retry")])
        self.assertEqual("".join(c.text for c in guide), GUIDE)
        self.assertEqual([c.page for c in report], [1, 3])
        self.assertEqual("".join(c.text for c in plain), LONG)
        self.assertEqual(shared[1].overlap_tokens, 4)
        self.assertTrue(shared[1].text.startswith("No data loss."))
        narrow = self.verify(load_note("Locks", LONG), ChunkSettings(10, 3))
        self.assertEqual(narrow[1].overlap_tokens, 0)
        self.assertEqual(shared[0].text[shared[1].start:], shared[1].text[:shared[0].end-shared[1].start])
        self.assertNotEqual(plain[0].chunk_id, shared[0].chunk_id)

    def test_large_page(self):
        report = load_file("test.pdf", BytesIO(pdf("word " * 400, "done")))
        chunks = self.verify(report)
        self.assertEqual([c.page for c in chunks], [1, 1, 1, 2])
        self.assertEqual(chunks[1].overlap_tokens, 32)
        self.assertEqual(chunks[-1].overlap_tokens, 0)

    def test_code(self):
        code = "~~~\n# comment\n  x = 1\n~~~\n"
        source = "# Top\n" + "a " * 14 + "\n" + code + "## Next\n" + "~~~\n" + "f(x)\n" * 50 + "~~~"
        chunks = self.verify(load_file("demo.md", BytesIO(source.encode())), ChunkSettings(18, 3))
        self.assertTrue(any(code in c.text for c in chunks))
        self.assertEqual(chunks[-1].headings, ("Top", "Next"))
        self.assertGreater(len(chunks), 4)

    def test_unicode_and_repetition(self):
        txt = "🔧 café 東京\n\n" * 4
        chunks = self.verify(load_file("u.txt", BytesIO(txt.encode())), ChunkSettings(4, 0))
        self.assertEqual(len(chunks), 4)
        self.assertEqual(len({c.content_sha256 for c in chunks}), 1)
        other = self.verify(load_note("other", txt + "more"), ChunkSettings(4, 0))
        self.assertNotEqual(other[0].chunk_id, chunks[0].chunk_id)
        self.assertEqual(other[0].content_sha256, chunks[0].content_sha256)
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            self.verify(load_note("id", "A" * 5000))
        self.verify(load_note("paragraph", "start\n\n" + "x " * 500))

    def test_limits(self):
        with self.assertRaisesRegex(ValueError, "512"):
            chunk_document(load_note("limit", "x " * 513), ChunkSettings(1, 0))
        self.assertEqual(len(chunk_document(load_note("limit", "x " * 512), ChunkSettings(1, 0))), 512)
        for args in [(0, 0), (255, 0), (10, 4), (10, -1), (10.5, 1)]:
            with self.assertRaises(ValueError):
                ChunkSettings(*args)


if __name__ == "__main__":
    for doc, config in examples():
        print(doc.title, repr(doc.text), config.identity)
        for c in chunk_document(doc, config):
            print(c.index, c.start, c.end, c.page, c.headings, c.token_count,
                  c.overlap_tokens, c.chunk_id[:12], repr(c.text))
