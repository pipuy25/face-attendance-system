"""Điểm nối với phần ML. Backend chỉ biết hai hàm enroll() và recognize().

- FakeRecognizer: bản giả để test và phát triển, không cần mô hình.
- InsightFaceRecognizer: gọi ml.face để lấy vector 512 chiều, lưu và tìm bằng pgvector.

Cả hai đều KHÔNG tự quyết định nhận hay từ chối: service.py mới so điểm với ngưỡng.
"""

from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Employee


@dataclass
class FaceResult:
    """status là "ok" hoặc mã lỗi của ảnh, vd no_face, multiple_faces, duplicate."""

    status: str
    employee_code: str | None = None  # ứng viên giống nhất
    score: float | None = None  # độ tương đồng cosine, càng cao càng giống


class BadImage(ValueError):
    """File gửi lên không giải mã được thành ảnh."""


class Recognizer(Protocol):
    version: str

    def enroll(
        self, db: Session, employee: Employee, images: list[bytes]
    ) -> FaceResult: ...

    def recognize(self, db: Session, image: bytes) -> FaceResult: ...


class FakeRecognizer:
    """Đọc "ảnh" dạng chữ, vd b"FAKE:NV001:0.92", b"FAKE:no_face".

    Ảnh thật thì trả về FAKE_DEFAULT_CODE (nếu có) để Frontend thử camera.
    """

    version = "fake"

    def enroll(
        self, db: Session, employee: Employee, images: list[bytes]
    ) -> FaceResult:
        for image in images:
            if image.startswith(b"FAKE:"):
                result = self.recognize(db, image)
                if result.status != "ok":
                    return result
        return FaceResult("ok", employee.code, 1.0)

    def recognize(self, db: Session, image: bytes) -> FaceResult:
        if not image.startswith(b"FAKE:"):
            if settings.fake_default_code:
                return FaceResult("ok", settings.fake_default_code, 0.9)
            return FaceResult("no_face")
        parts = image.decode("ascii", errors="ignore").strip().split(":")
        if parts[1] in ("no_face", "multiple_faces"):
            return FaceResult(parts[1])
        return FaceResult("ok", parts[1], float(parts[2]) if len(parts) > 2 else 0.9)


# ---------- Lưu và tìm vector bằng pgvector ----------
def to_pgvector(vector) -> str:
    """pgvector nhận vector dạng chữ: [0.1,0.2,...]"""
    return "[" + ",".join(str(float(x)) for x in vector) + "]"


def save_embedding(db: Session, employee_id: int, vector, version: str) -> None:
    """Mỗi người một mẫu cho mỗi phiên bản mô hình. Đăng ký lại thì thay mẫu cũ."""
    db.execute(
        text(
            """
            INSERT INTO face_embeddings (employee_id, embedding, model_version)
            VALUES (:employee_id, CAST(:vector AS vector), :version)
            ON CONFLICT (employee_id, model_version)
            DO UPDATE SET embedding = EXCLUDED.embedding, created_at = now()
            """
        ),
        {
            "employee_id": employee_id,
            "vector": to_pgvector(vector),
            "version": version,
        },
    )


def find_nearest(db: Session, vector, version: str) -> tuple[str, float] | None:
    """Người giống nhất và điểm. Toán tử <=> là khoảng cách cosine, nên điểm = 1 - nó.

    Chỉ so với mẫu cùng phiên bản mô hình: vector của hai mô hình không so được.
    Vẫn tìm cả nhân viên đã nghỉ để service.py báo đúng lý do employee_inactive.
    """
    row = db.execute(
        text(
            """
            SELECT e.code, 1 - (f.embedding <=> CAST(:vector AS vector)) AS score
            FROM face_embeddings f
            JOIN employees e ON e.id = f.employee_id
            WHERE f.model_version = :version
            ORDER BY f.embedding <=> CAST(:vector AS vector)
            LIMIT 1
            """
        ),
        {"vector": to_pgvector(vector), "version": version},
    ).first()
    return (row.code, float(row.score)) if row else None


# ---------- Mô hình thật ----------
def decode_bgr(image: bytes):
    """bytes JPEG/PNG -> mảng BGR uint8 mà ml.face cần (cv2 tự xoay theo EXIF)."""
    import cv2
    import numpy as np

    try:
        bgr = cv2.imdecode(np.frombuffer(image, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error as exc:
        raise BadImage("Không đọc được ảnh") from exc
    if bgr is None:
        raise BadImage("Không đọc được ảnh")
    return bgr


class InsightFaceRecognizer:
    def __init__(self, engine, version: str, face_error: type[Exception]) -> None:
        self.engine = engine
        self.version = version
        self.face_error = face_error
        self.lock = Lock()  # một Engine dùng chung, mỗi lúc chỉ một request được gọi

    @classmethod
    def load(cls) -> "InsightFaceRecognizer":
        from ml import face

        return cls(face.Engine(), face.MODEL_ID, face.FaceError)

    def enroll(
        self, db: Session, employee: Employee, images: list[bytes]
    ) -> FaceResult:
        frames = [decode_bgr(image) for image in images]
        try:
            with self.lock:
                vector = self.engine.enroll(frames)
        except self.face_error as exc:
            return FaceResult(str(exc))
        save_embedding(db, employee.id, vector, self.version)
        return FaceResult("ok", employee.code, 1.0)

    def recognize(self, db: Session, image: bytes) -> FaceResult:
        frame = decode_bgr(image)
        try:
            with self.lock:
                vector = self.engine.extract(frame)
        except self.face_error as exc:
            # Mặt quá nhỏ cũng coi như không thấy mặt: đều nhắc đứng gần hơn
            multiple = str(exc) == "multiple_faces"
            return FaceResult("multiple_faces" if multiple else "no_face")
        nearest = find_nearest(db, vector, self.version)
        if nearest is None:  # chưa ai đăng ký khuôn mặt
            return FaceResult("ok")
        code, score = nearest
        return FaceResult("ok", code, score)


@lru_cache
def get_recognizer() -> Recognizer:
    """Nạp một lần khi khởi động rồi dùng chung cho mọi request."""
    if settings.recognizer == "fake":
        return FakeRecognizer()
    if settings.recognizer == "insightface":
        return InsightFaceRecognizer.load()
    raise ValueError(f"RECOGNIZER không hợp lệ: '{settings.recognizer}'")
