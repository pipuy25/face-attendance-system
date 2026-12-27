"""Prepare only buffalo_sc. This module also runs in a bare Python build stage."""

import os
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_sc.zip"
DIGEST = "57d31b56b6ffa911c8a73cfc1707c73cab76efe7f13b675a05223bf42de47c72"
FILES = {
    "det_500m.onnx": "5e4447f50245bbd7966bd6c0fa52938c61474a04ec7def48753668a9d8b4ea3a",
    "w600k_mbf.onnx": "9cc6e4a75f0e2bf0b1aed94578f144d15175f357bdc05e815e5c4a02b319eb4f",
}


def _verified(path: Path, digest: str) -> bool:
    return path.is_file() and sha256(path.read_bytes()).hexdigest() == digest


def _store(path: Path, data: bytes) -> None:
    # Workers must never observe a partially written ZIP or ONNX file.
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        output.write(data)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _download() -> bytes:
    for attempt in range(3):
        try:
            with urlopen(URL, timeout=90) as response:
                return response.read(16_000_000)
        except (URLError, TimeoutError, ConnectionError) as exc:
            if attempt == 2:
                raise RuntimeError(
                    "Cannot download buffalo_sc. Preload FACE_MODEL_CACHE."
                ) from exc
            sleep(2**attempt)


def weights() -> Path:
    """Return the checked ONNX folder. FACE_MODEL_OFFLINE=1 forbids downloading."""
    root = (
        Path(os.getenv("FACE_MODEL_CACHE") or Path(__file__).parent / ".cache")
        .expanduser()
        .resolve()
    )
    folder = root / "buffalo_sc"
    archive = root / "buffalo_sc.zip"
    if {p.name for p in folder.glob("*.onnx")} - FILES.keys():
        raise RuntimeError(f"Unexpected ONNX files in {folder}")
    if all(_verified(folder / name, digest) for name, digest in FILES.items()):
        return folder

    data = archive.read_bytes() if archive.is_file() else b""
    if sha256(data).hexdigest() != DIGEST:
        if os.getenv("FACE_MODEL_OFFLINE", "").lower() in ("1", "yes", "true", "on"):
            raise RuntimeError(
                f"Offline: missing or invalid buffalo_sc. Provide a verified {archive}"
            )
        data = _download()
        if sha256(data).hexdigest() != DIGEST:
            raise RuntimeError("Unexpected buffalo_sc ZIP checksum")
        root.mkdir(parents=True, exist_ok=True)
        _store(archive, data)

    folder.mkdir(parents=True, exist_ok=True)
    with ZipFile(BytesIO(data)) as source:
        for name, digest in FILES.items():
            blob = source.read(name)
            if sha256(blob).hexdigest() != digest:
                raise RuntimeError(f"Invalid model checksum: {name}")
            _store(folder / name, blob)
    return folder


if __name__ == "__main__":
    print(weights())
