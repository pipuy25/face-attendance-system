"""Public interface for the attendance backend. Images are BGR uint8 arrays."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL_ID = "buffalo_sc-v0.7-320-l2-v1"
URL = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_sc.zip"
DIGEST = "57d31b56b6ffa911c8a73cfc1707c73cab76efe7f13b675a05223bf42de47c72"
FILES = {
    "det_500m.onnx": "5e4447f50245bbd7966bd6c0fa52938c61474a04ec7def48753668a9d8b4ea3a",
    "w600k_mbf.onnx": "9cc6e4a75f0e2bf0b1aed94578f144d15175f357bdc05e815e5c4a02b319eb4f",
}
DEFAULT = 0.70


def weights():
    folder = ROOT / ".cache" / "buffalo_sc"
    folder.mkdir(parents=True, exist_ok=True)

    def valid():
        return all(
            (folder / k).is_file()
            and sha256((folder / k).read_bytes()).hexdigest() == v
            for k, v in FILES.items()
        )

    if not valid():
        archive = folder.parent / "buffalo_sc.zip"
        if not archive.exists() or sha256(archive.read_bytes()).hexdigest() != DIGEST:
            with urlopen(URL, timeout=90) as response:
                data = response.read(16_000_000)
            if sha256(data).hexdigest() != DIGEST:
                raise RuntimeError("Unexpected InsightFace model checksum")
            archive.write_bytes(data)
        with ZipFile(archive) as z:
            for k in FILES:
                (folder / k).write_bytes(z.read(k))
    if not valid() or {f.name for f in folder.glob("*.onnx")} != set(FILES):
        raise RuntimeError("Invalid model directory")
    return folder


class FaceError(ValueError):
    """Stable error code for translation by the frontend."""


def unit(v):
    v = np.asarray(v, dtype=np.float32)
    if v.shape != (512,) or not np.isfinite(v).all():
        raise FaceError("bad_vector")
    norm = np.linalg.norm(v)
    if not np.isfinite(norm) or norm < 1e-8:
        raise FaceError("bad_vector")
    return v / norm


class Engine:
    def __init__(self):
        from insightface.app import FaceAnalysis

        self.app = FaceAnalysis(
            name=str(weights()),
            allowed_modules=["detection", "recognition"],
            providers=["CPUExecutionProvider"],
        )
        self.app.prepare(ctx_id=-1, det_size=(320, 320), det_thresh=0.55)

    def extract(self, image):
        if (
            not isinstance(image, np.ndarray)
            or image.ndim != 3
            or image.shape[2] != 3
            or image.dtype != np.uint8
            or image.size == 0
        ):
            raise FaceError("bad_image")
        faces = self.app.get(image)
        if len(faces) != 1:
            raise FaceError("multiple_faces" if faces else "no_face")
        face = faces[0]
        x, y, r, b = face.bbox
        if min(r - x, b - y) < 64:
            raise FaceError("small_face")
        return unit(face.embedding)

    def enroll(self, images):
        if not 3 <= len(images) <= 5:
            raise FaceError("need_3_to_5")
        vectors = np.stack([self.extract(img) for img in images])
        similarities = (vectors @ vectors.T)[np.triu_indices(len(images), 1)]
        if similarities.max() > 0.99999:
            raise FaceError("duplicate")
        if similarities.min() < 0.30:
            raise FaceError("inconsistent")
        return unit(vectors.mean(axis=0))


@dataclass(frozen=True)
class Decision:
    status: str
    employee_id: str | None
    score: float
    threshold: float
    model: str = MODEL_ID


def decide(best_id, score, threshold=DEFAULT):
    if not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise FaceError("bad_threshold")
    if not best_id or not np.isfinite(score) or abs(score) > 1.00001:
        raise FaceError("bad_candidate")
    score = float(np.clip(score, -1, 1))
    if score >= threshold:
        return Decision("match", best_id, score, threshold)
    return Decision("unknown", None, score, threshold)


def match(query, gallery, threshold=DEFAULT):
    """In-memory exact cosine reference. For pgvector use decide(id, 1-distance, threshold)."""
    if not gallery:
        raise FaceError("empty_gallery")
    q = unit(query)
    scores = {key: float(unit(v) @ q) for key, v in gallery.items()}
    key = max(scores, key=scores.get)
    return decide(key, scores[key], threshold)
