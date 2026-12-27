"""Test adapter InsightFace. Phần lớn dùng Engine giả nên CI không cần tải mô hình."""

import os

import pytest
from conftest import ADMIN
from sqlalchemy import text

from app import recognizer as module
from app.main import app
from app.recognizer import BadImage, InsightFaceRecognizer, get_recognizer

VERSION = "test-v1"


class StubError(ValueError):
    pass


def vector(*head):
    return [*head, *([0.0] * (512 - len(head)))]


class StubEngine:
    """Ảnh là chữ: tên người -> vector, hoặc "!mã_lỗi" -> ném lỗi như ml.face."""

    people = {
        "an": vector(1.0),
        "binh": vector(0.0, 1.0),
        "giong_an": vector(0.8, 0.0, 0.6),  # cosine với an = 0.8
        "khach": vector(0.3, 0.3, 0.9055),  # không giống ai
    }

    def extract(self, image):
        if image.startswith("!"):
            raise StubError(image[1:])
        return self.people[image]

    def enroll(self, images):
        return self.extract(images[0])


@pytest.fixture
def use_stub(client, monkeypatch):
    def decode(data):
        if data == b"hong":
            raise BadImage("Không đọc được ảnh")
        return data.decode()

    def use(version=VERSION):
        stub = InsightFaceRecognizer(StubEngine(), version, StubError)
        app.dependency_overrides[get_recognizer] = lambda: stub

    monkeypatch.setattr(module, "decode_bgr", decode)
    use()
    return use


@pytest.fixture
def enroll(client, use_stub):
    def send(employee_id, content):
        files = [("images", ("a.jpg", content.encode(), "image/jpeg"))] * 3
        url = f"/api/v1/employees/{employee_id}/face"
        return client.post(url, files=files, headers=ADMIN)

    return send


def test_recognizes_the_right_person(add_employee, enroll, check):
    assert enroll(add_employee("NV001"), "an").status_code == 200
    assert enroll(add_employee("NV002"), "binh").status_code == 200
    result = check("in", "giong_an")
    assert (result["accepted"], result["employee_code"]) == (True, "NV001")
    assert result["score"] == pytest.approx(0.8, abs=1e-4)
    assert check("in", "binh")["employee_code"] == "NV002"


def test_stranger_is_unknown_but_score_is_logged(client, add_employee, enroll, check):
    enroll(add_employee("NV001"), "an")
    result = check("in", "khach")
    assert (result["accepted"], result["reason"]) == (False, "unknown")
    [log] = client.get("/api/v1/recognition-logs", headers=ADMIN).json()
    assert log["score"] == pytest.approx(0.3, abs=1e-3)
    assert log["employee_id"] is None


def test_nobody_enrolled(add_employee, use_stub, check):
    add_employee("NV001")
    result = check("in", "an")
    assert (result["reason"], result["score"]) == ("unknown", None)


def test_enroll_again_replaces_old_template(add_employee, enroll, check, engine):
    employee_id = add_employee("NV001")
    enroll(employee_id, "an")
    enroll(employee_id, "binh")
    assert check("in", "an")["reason"] == "unknown"
    assert check("in", "binh")["accepted"] is True
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM face_embeddings")) == 1


def test_other_model_version_is_ignored(add_employee, enroll, use_stub, check):
    enroll(add_employee("NV001"), "an")
    use_stub("test-v2")
    assert check("in", "an")["reason"] == "unknown"


def test_inactive_employee_reason(client, add_employee, enroll, check):
    employee_id = add_employee("NV001")
    enroll(employee_id, "an")
    body = {"is_active": False}
    client.patch(f"/api/v1/employees/{employee_id}", json=body, headers=ADMIN)
    assert check("in", "an")["reason"] == "employee_inactive"


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        ("no_face", "no_face"),
        ("small_face", "no_face"),
        ("multiple_faces", "multiple_faces"),
    ],
)
def test_check_maps_ml_errors(use_stub, check, code, reason):
    assert check("in", f"!{code}")["reason"] == reason


@pytest.mark.parametrize("code", ["no_face", "small_face", "duplicate", "inconsistent"])
def test_enroll_errors_return_422(client, add_employee, enroll, code):
    employee_id = add_employee("NV001")
    response = enroll(employee_id, f"!{code}")
    assert response.status_code == 422
    assert response.json()["detail"] != "Ảnh không dùng được"  # có câu giải thích riêng
    employee = client.get(f"/api/v1/employees/{employee_id}", headers=ADMIN).json()
    assert employee["face_enrolled_at"] is None


def test_broken_image_returns_422(client, use_stub):
    response = client.post(
        "/api/v1/attendance/check",
        data={"action": "in"},
        files={"image": ("a.jpg", b"hong", "image/jpeg")},
    )
    assert response.status_code == 422


def test_ready_reports_version_in_use(client, use_stub):
    assert client.get("/ready").json()["recognizer"] == VERSION


# ---------- Mô hình thật: chỉ chạy khi đặt RUN_FACE_MODEL=1 ----------
@pytest.mark.skipif(
    os.getenv("RUN_FACE_MODEL") != "1", reason="Đặt RUN_FACE_MODEL=1 để chạy mô hình"
)
def test_real_model(client, add_employee):
    import cv2
    from ml.samples import dataset

    def jpeg(frame):
        return ("a.jpg", cv2.imencode(".jpg", frame)[1].tobytes(), "image/jpeg")

    real = InsightFaceRecognizer.load()
    app.dependency_overrides[get_recognizer] = lambda: real
    enrolled, probes = dataset()
    for code, frames in enrolled.items():
        response = client.post(
            f"/api/v1/employees/{add_employee(code)}/face",
            files=[("images", jpeg(frame)) for frame in frames],
            headers=ADMIN,
        )
        assert response.status_code == 200, response.text
    for truth, frame in probes:
        result = client.post(
            "/api/v1/attendance/check",
            data={"action": "in"},
            files={"image": jpeg(frame)},
        ).json()
        print(truth, result["employee_code"], result["score"])
        assert result["employee_code"] == truth
