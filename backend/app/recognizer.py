"""Điểm nối với phần ML. Backend chỉ biết hai hàm enroll() và recognize().

FakeRecognizer giúp Backend và Frontend làm việc khi InsightFace chưa xong.
InsightFaceRecognizer bọc ml.face.Engine để Backend gọi vào không đổi interface.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Protocol

from app.config import settings


@dataclass
class FaceResult:
    """ML trả ứng viên giống nhất và điểm số; Backend so điểm với ngưỡng."""

    status: Literal["ok", "no_face", "multiple_faces"]
    employee_code: str | None = None
    score: float | None = None


class Recognizer(Protocol):
    def enroll(self, employee_code: str, images: list[bytes]) -> FaceResult: ...

    def recognize(self, image: bytes) -> FaceResult: ...


class FakeRecognizer:
    """Đọc "ảnh" dạng chữ, vd b"FAKE:NV001:0.92", b"FAKE:no_face".

    Ảnh thật thì trả về FAKE_DEFAULT_CODE (nếu có) để Frontend thử camera.
    """

    def enroll(self, employee_code: str, images: list[bytes]) -> FaceResult:
        for image in images:
            if image.startswith(b"FAKE:"):
                result = self.recognize(image)
                if result.status != "ok":
                    return result
        return FaceResult("ok", employee_code, 1.0)

    def recognize(self, image: bytes) -> FaceResult:
        if not image.startswith(b"FAKE:"):
            if settings.fake_default_code:
                return FaceResult("ok", settings.fake_default_code, 0.9)
            return FaceResult("no_face")
        parts = image.decode("ascii", errors="ignore").strip().split(":")
        if parts[1] in ("no_face", "multiple_faces"):
            return FaceResult(parts[1])
        return FaceResult(
            "ok", parts[1], float(parts[2]) if len(parts) > 2 else 0.9
        )


def _decode_bgr(image_bytes: bytes):
    import cv2
    import numpy as np

    buf = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        return np.empty((0, 0, 3), dtype=np.uint8)
    return img


class InsightFaceRecognizer:
    """Adapter bọc ml.face.Engine.

    Chuyển bytes -> BGR uint8 numpy array rồi gọi ml.face.
    Giữ logic so ngưỡng FACE_THRESHOLD ở tầng Backend.
    """

    def __init__(self) -> None:
        from ml import face

        self.face = face
        self.engine = face.Engine()

    def extract_embedding(self, image: bytes):
        """Lấy vector 512 chiều để lưu vào pgvector."""
        bgr = _decode_bgr(image)
        return self.engine.extract(bgr)

    def enroll(self, employee_code: str, images: list[bytes]) -> FaceResult:
        bgr_images = [_decode_bgr(img) for img in images]
        try:
            self.engine.enroll(bgr_images)
            return FaceResult("ok", employee_code, 1.0)
        except self.face.FaceError as exc:
            code = str(exc)
            if code in ("no_face", "multiple_faces"):
                return FaceResult(code)
            raise

    def recognize(self, image: bytes) -> FaceResult:
        """Lấy vector để đối chiếu; so ngưỡng FACE_THRESHOLD ở tầng Backend."""
        bgr = _decode_bgr(image)
        try:
            _embedding = self.engine.extract(bgr)
            # Khi nối pgvector: query cosine distance -> score = 1 - distance
            # rồi so với settings.face_threshold.
            return FaceResult("ok", None, None)
        except self.face.FaceError as exc:
            code = str(exc)
            if code in ("no_face", "multiple_faces"):
                return FaceResult(code)
            return FaceResult("no_face")


@lru_cache
def get_recognizer() -> Recognizer:
    if settings.recognizer == "fake":
        return FakeRecognizer()
    if settings.recognizer == "insightface":
        return InsightFaceRecognizer()
    raise NotImplementedError(
        f"Chưa tích hợp recognizer '{settings.recognizer}'"
    )