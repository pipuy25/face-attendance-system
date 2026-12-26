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