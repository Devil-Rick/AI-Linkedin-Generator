"""Pinned Apache-2.0 sentence-transformers/all-MiniLM-L6-v2 asset contract."""
import hashlib
from pathlib import Path

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = {
    "onnx/model.onnx": (90405214, "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452"),
    "tokenizer.json": (466247, "cb202bfe2e3c98645018a6d12f182a434c9d3e02"),
    "tokenizer_config.json": (350, "c79f2b6a0cea6f4b564fed1938984bace9d30ff0"),
    "special_tokens_map.json": (112, "e7b0375001f109a6b8873d756ad4f7bbb15fbaa5"),
    "sentence_bert_config.json": (53, "59d594003bf59880a884c574bf88ef7555bb0202"),
    "config.json": (612, "72b987fd805cfa2b58c4c8c952b274a11bfd5a00"),
    "modules.json": (349, "952a9b81c0bfd99800fabf352f69c7ccd46c5e43"),
    "1_Pooling/config.json": (190, "d1514c3162bbe87b343f565fadc62e6c06f04f03"),
}


def verify(path: Path, name: str) -> str:
    size, expected = FILES[name]
    if path.stat().st_size != size:
        raise ValueError("Invalid MiniLM asset size.")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    actual = digest
    if len(expected) == 40:
        actual = hashlib.sha1(f"blob {size}\0".encode() + path.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError("Invalid MiniLM asset digest.")
    return digest
