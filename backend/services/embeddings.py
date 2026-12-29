"""Single-process CPU MiniLM. All expensive calls are synchronous worker operations."""
from pathlib import Path
from threading import RLock

from starlette.concurrency import run_in_threadpool

from backend.core.config import embedding_threads
from backend.schemas.knowledge import MAX_CHARACTERS
from backend.services.minilm_assets import FILES, verify

ROOT = Path("/models/minilm")
MAX_SEQUENCE = 256
MAX_BATCH = 4
WIDTH = 384
_lock = RLock()
_tokenizer = None
_session = None


class EmbeddingError(RuntimeError):
    """Sanitized operational failure."""


class InputError(ValueError):
    """A caller can correct the input without changing the model."""


def _tokenizer_once():
    global _tokenizer
    if _tokenizer is None:
        from tokenizers import Tokenizer

        for name in FILES:
            if name != "onnx/model.onnx":
                verify(ROOT / name, name)
        tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
        tokenizer.no_truncation()
        tokenizer.no_padding()
        if tokenizer.encode("").ids != [101, 102] or tokenizer.token_to_id("[PAD]") != 0:
            raise EmbeddingError("Unexpected tokenizer contract.")
        _tokenizer = tokenizer
    return _tokenizer


def encode(text: str, *, special: bool = True):
    """Untruncated encoding. Chunk planning may inspect longer source regions."""
    if not isinstance(text, str) or len(text) > MAX_CHARACTERS:
        raise InputError("Invalid text length.")
    with _lock:
        try:
            encoded = _tokenizer_once().encode(text, add_special_tokens=special)
        except Exception:
            raise EmbeddingError("Local tokenizer unavailable.") from None
    if any(token == 100 and end - start > 100
           for token, (start, end) in zip(encoded.ids, encoded.offsets)):
        raise InputError("Split an oversized unrecognized word before indexing.")
    return encoded


def _session_once():
    global _session
    if _session is None:
        import onnxruntime as ort

        name = "onnx/model.onnx"
        verify(ROOT / name, name)
        options = ort.SessionOptions()
        options.intra_op_num_threads = embedding_threads()
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.log_severity_level = 4
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        session = ort.InferenceSession(str(ROOT / name), options, providers=["CPUExecutionProvider"])
        inputs = {item.name: (item.type, len(item.shape)) for item in session.get_inputs()}
        expected = {key: ("tensor(int64)", 2) for key in ("input_ids", "attention_mask", "token_type_ids")}
        output, = session.get_outputs()
        if (inputs != expected or output.name != "last_hidden_state" or
                output.type != "tensor(float)" or len(output.shape) != 3 or output.shape[2] != WIDTH):
            raise EmbeddingError("Unexpected MiniLM graph.")
        _session = session
    return _session


def _inputs(texts):
    import numpy as np

    rows = [encode(text) for text in texts]
    width = max(len(row.ids) for row in rows)
    if width > MAX_SEQUENCE:
        raise InputError("Shorten input to 256 tokens including special tokens.")
    if any(len(row.ids) <= 2 or all(i == 100 for i in row.ids[1:-1]) for row in rows):
        raise InputError("Supply recognizable text.")
    for row in rows:
        row.pad(width, pad_id=0)
    return {
        "input_ids": np.asarray([row.ids for row in rows], dtype=np.int64),
        "attention_mask": np.asarray([row.attention_mask for row in rows], dtype=np.int64),
        "token_type_ids": np.asarray([row.type_ids for row in rows], dtype=np.int64),
    }


def _pool(hidden, mask):
    import numpy as np

    if hidden.shape != (*mask.shape, WIDTH) or not np.isfinite(hidden).all():
        raise EmbeddingError("Invalid token embeddings.")
    weights = mask[:, :, None].astype(np.float32)
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        means = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
        norms = np.linalg.norm(means, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or (norms <= 0).any():
            raise EmbeddingError("Invalid embedding norm.")
        vectors = means / norms
    if not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5):
        raise EmbeddingError("Invalid normalized embeddings.")
    return vectors


def embed_batch(texts: list[str] | tuple[str, ...]):
    """Return float32 rows in caller order. No session or database work on import."""
    if not isinstance(texts, (list, tuple)) or not 1 <= len(texts) <= MAX_BATCH:
        raise InputError("Supply one to four passages.")
    with _lock:
        try:
            inputs = _inputs(tuple(texts))
            hidden, = _session_once().run(["last_hidden_state"], inputs)
            return _pool(hidden, inputs["attention_mask"])
        except (InputError, EmbeddingError):
            raise
        except MemoryError:
            raise EmbeddingError("Insufficient memory for local inference.") from None
        except Exception:
            raise EmbeddingError("Local embedding unavailable.") from None


def embed_chunk(text: str):
    return embed_batch([text])[0]


def embed_query(query: str):
    if not isinstance(query, str) or len(query) > 1000:
        raise InputError("Use at most 1,000 query characters.")
    return embed_chunk(query)


async def embed_async(value: str | list[str]):
    """Query or document batch for async callers. Keep CPU work off the event loop."""
    return await run_in_threadpool(embed_query if isinstance(value, str) else embed_batch, value)


def close_embeddings() -> None:
    global _session, _tokenizer
    with _lock:
        _session = _tokenizer = None
