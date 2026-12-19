"""Build-time only. Download one pinned Qwen2.5 Instruct GGUF."""
import argparse
import hashlib
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from src.inference.local import MODELS


def fetch(size, path):
    revision, expected = MODELS[size]
    url = (f"https://huggingface.co/Qwen/Qwen2.5-{size}B-Instruct-GGUF/resolve/"
           f"{revision}/qwen2.5-{size}b-instruct-q4_k_m.gguf")
    with NamedTemporaryFile(dir=path.parent, delete=False) as target:
        partial = Path(target.name)
        try:
            with urlopen(url, timeout=120) as source:
                shutil.copyfileobj(source, target)
            target.seek(0)
            if hashlib.file_digest(target, "sha256").hexdigest() != expected:
                raise ValueError("GGUF checksum mismatch")
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("size", choices=MODELS)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    fetch(args.size, args.path)
