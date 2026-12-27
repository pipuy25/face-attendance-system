"""Public interface for the attendance backend. Images are BGR uint8 arrays."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from .model_cache import weights

ROOT = Path(__file__).resolve().parent
MODEL_ID = "buffalo_sc-v0.7-320-l2-v1"
EMBEDDING_DIM = 512
DEFAULT = 0.60
BGRImage = NDArray[np.uint8]
Embedding = NDArray[np.float32]


class FaceError(ValueError):
    """Stable error code for translation by the frontend."""


def unit(v) -> Embedding:
    try:
        v = np.asarray(v, dtype=np.float32)
    except (TypeError, ValueError, OverflowError) as exc:
        raise FaceError("bad_vector") from exc
    if v.shape != (EMBEDDING_DIM,) or not np.isfinite(v).all():
        raise FaceError("bad_vector")
    norm = np.linalg.norm(v)
    if not np.isfinite(norm) or norm < 1e-8:
        raise FaceError("bad_vector")
    return v / norm


class Engine:
    """One CPU engine per process. Serialize calls as in InsightFaceRecognizer."""

    def __init__(self) -> None:
        from insightface.app import FaceAnalysis

        self.app = FaceAnalysis(
            name=str(weights()),
            allowed_modules=["detection", "recognition"],
            providers=["CPUExecutionProvider"],
        )
        self.app.prepare(ctx_id=-1, det_size=(320, 320), det_thresh=0.55)

    def extract(self, image: BGRImage) -> Embedding:
        """Exactly one face in BGR uint8 H×W×3 -> unit float32[512] or FaceError."""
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

    def enroll(self, images: Sequence[BGRImage]) -> Embedding:
        """Pool 3–5 distinct, consistent views into a single unit float32[512]."""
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
    status: Literal["match", "unknown"]
    employee_id: str | None
    score: float
    threshold: float
    model: str = MODEL_ID


def decide(best_id: str, score: float, threshold: float = DEFAULT) -> Decision:
    if not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise FaceError("bad_threshold")
    if not best_id or not np.isfinite(score) or abs(score) > 1.00001:
        raise FaceError("bad_candidate")
    score = float(np.clip(score, -1, 1))
    if score >= threshold:
        return Decision("match", best_id, score, threshold)
    return Decision("unknown", None, score, threshold)


def match(
    query: Embedding, gallery: Mapping[str, Embedding], threshold: float = DEFAULT
) -> Decision:
    """In-memory reference only. The backend applies its own threshold after pgvector."""
    if not gallery:
        raise FaceError("empty_gallery")
    q = unit(query)
    scores = {key: float(unit(v) @ q) for key, v in gallery.items()}
    key = max(scores, key=scores.get)
    return decide(key, scores[key], threshold)
