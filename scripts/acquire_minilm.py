"""Explicit Docker provisioning only. No downloads from application code."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from backend.services.minilm_assets import FILES, REVISION, verify


def acquire(root: Path):
    base = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}"
    for name, (size, _) in FILES.items():
        path = root / name
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            with NamedTemporaryFile(dir=root) as temp:
                with urlopen(f"{base}/{name}", timeout=90) as response:
                    remaining = size + 1
                    while remaining and (part := response.read(min(remaining, 65536))):
                        temp.write(part)
                        remaining -= len(part)
                temp.flush()
                verify(Path(temp.name), name)
                path.hardlink_to(temp.name)
                path.chmod(0o444)
        print(name, verify(path, name))


if __name__ == "__main__":
    acquire(Path("/models/minilm"))
