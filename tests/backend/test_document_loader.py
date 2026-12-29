"""Synthetic fixtures only. Run as a module to print the reproducible demonstration."""
from io import BytesIO
import subprocess
import sys
import unittest
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend.services.document_loader import DocumentError, load_file, load_note

TXT = "\ufeffMoved I/O outside the transaction.\r\nStaging: 12% fewer waits ✓"
MD = "# Runbook\n\n- Keep job_id.\n\n## Retry\n\n```python\n# internal\n    retry(job_id)\n```\n"
NOTE = "I led the rollout in May.\rResults may not generalize."


def pdf(*lines: str, encrypted=False) -> bytes:
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    for line in lines:
        page = writer.add_blank_page(width=600, height=800)
        if line:
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
            })
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 40 700 Td ({line}) Tj ET".encode("ascii"))
            page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypted:
        writer.encrypt("synthetic")
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def examples():
    yield load_file("../staging.txt", BytesIO(TXT.encode()))
    yield load_file("guide.md", BytesIO(MD.encode()))
    yield load_file("report.pdf", BytesIO(pdf("Pilot in May", "", "No production claim")))
    yield load_note("Rollout", NOTE)


class LoaderTests(unittest.TestCase):
    def test_worker_limits_in_child(self):
        probe = """
import resource as r
from backend.services.pdf_worker import limit_resources
limit_resources()
for kind, cap in [(r.RLIMIT_CPU, 10), (r.RLIMIT_AS, 256 * 1024**2),
                  (r.RLIMIT_CORE, 0), (r.RLIMIT_FSIZE, 0)]:
    assert r.getrlimit(kind) == (cap, cap)
try:
    bytearray(257 * 1024**2)
except MemoryError:
    pass
else:
    raise AssertionError("address space cap missing")
"""
        subprocess.run([sys.executable, "-c", probe], check=True, timeout=5)

    def test_sources(self):
        txt, md, report, note = examples()
        self.assertEqual(txt.filename, "staging.txt")
        self.assertEqual(txt.text, TXT[1:].replace("\r\n", "\n"))
        self.assertEqual(md.text, MD)
        self.assertEqual([b.heading for b in md.boundaries], ["Runbook", "Retry"])
        self.assertEqual("".join(md.text[b.start:b.end] for b in md.boundaries), MD)
        self.assertEqual([b.page for b in report.boundaries], [1, 2, 3])
        self.assertEqual([report.text[b.start:b.end] for b in report.boundaries],
                         ["Pilot in May", "", "No production claim"])
        self.assertIn("Page 2", report.warnings[0])
        self.assertEqual(note.text, NOTE.replace("\r", "\n"))
        self.assertIsNone(note.filename)
        self.assertEqual(note.title, "Rollout")

    def test_identity(self):
        first = load_note("A", "π\r\nλ")
        same = load_file(r"C:\fakepath\demo.txt", BytesIO("π\r\nλ".encode()))
        other = load_note("B", "π\nλ")
        self.assertEqual(same.filename, "demo.txt")
        self.assertEqual(first.raw_sha256, same.raw_sha256)
        self.assertNotEqual(first.raw_sha256, other.raw_sha256)
        self.assertEqual(first.normalized_sha256, other.normalized_sha256)
        self.assertNotIn("π", repr(first))

    def test_literals(self):
        text = "<script>alert(1)</script>\n~~~\n# hidden\n~~~\n\n\tλ = 0\n"
        doc = load_file("demo.md", BytesIO(text.encode()), "text/markdown")
        self.assertEqual(doc.text, text)
        self.assertEqual(len(doc.boundaries), 1)
        self.assertIsNone(doc.boundaries[0].heading)

    def test_rejections(self):
        for name, data, message in [
            ("a.docx", b"secret", "Use .txt"), ("a.txt", b"\xff", "UTF-8"),
            ("a.txt", b"a\x00b", "binary"), ("a.txt", b"", "nonempty"),
            ("a.md", b" \n\t", "nonempty"), ("a.txt", b"%PDF-1.7", "extension"),
            ("secret\u202e.txt", b"x", "printable"), ("a.pdf", b"secret", "Invalid PDF"),
            ("a.pdf", b"%PDF-1.7\nsecret\n%%EOF", "Invalid PDF"),
            ("a.pdf", pdf("", encrypted=True), "unencrypted"),
            ("a.pdf", pdf(""), "OCR"), ("a.pdf", pdf(*([""] * 51)), "50 PDF"),
            ("a.pdf", pdf("x" * 100001), "100,000"),
            ("a.txt", b"x" * 100001, "100,000"),
            ("a.txt", b"x" * (5 * 1024**2 + 1), "5 MiB"),
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(DocumentError, message) as error:
                load_file(name, BytesIO(data))
            self.assertNotIn("secret", str(error.exception))

    def test_limits(self):
        with self.assertRaisesRegex(DocumentError, "media type"):
            load_file("demo.txt", BytesIO(b"x"), "application/pdf")
        for title, text in [("", "ok"), ("a", "\u200b"), ("a", "x" * 100001)]:
            with self.assertRaises(DocumentError):
                load_note(title, text)
        self.assertEqual(len(load_note("ok", "x" * 100000).text), 100000)
        with patch("backend.services.document_loader.WALL_SECONDS", 0.001):
            with self.assertRaisesRegex(DocumentError, "budget"):
                load_file("demo.pdf", BytesIO(pdf("ok")))


if __name__ == "__main__":
    for example in examples():
        print(example.model_dump_json())
    for name, data in [("a.docx", b"unsupported"), ("a.pdf", b"%PDF-1.7\nbad\n%%EOF")]:
        try:
            load_file(name, BytesIO(data))
        except DocumentError as error:
            print(str(error))
