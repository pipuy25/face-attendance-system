"""Điểm nối với phần ML. Backend chỉ biết hai hàm enroll() và recognize().

FakeRecognizer giúp Backend và Frontend làm việc khi InsightFace chưa xong.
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

    Ảnh thật thì trả về FAKE_DEFAULT_CODE (nếu có cấu hình) để Frontend thử camera.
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
        return FaceResult("ok", parts[1], float(parts[2]) if len(parts) > 2 else 0.9)


@lru_cache
def get_recognizer() -> Recognizer:
    if settings.recognizer == "fake":
        return FakeRecognizer()
    # Khi ML xong: import lớp của họ và trả về tại đây, phần còn lại không đổi.
    raise NotImplementedError(f"Chưa tích hợp recognizer '{settings.recognizer}'")
