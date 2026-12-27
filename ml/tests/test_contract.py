"""Public API, offline cache and optional backend integration without PostgreSQL."""

import os
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pytest

from ml import face, model_cache
from ml.calibrate import select_threshold


@pytest.mark.parametrize("count", [3, 5])
def test_engine_contract(count):
    def detect(image):
        embedding = np.zeros(512)
        embedding[0] = 1
        embedding[image[0, 0, 0]] = 0.2
        return [SimpleNamespace(bbox=(0, 0, 100, 100), embedding=embedding)]

    engine = face.Engine.__new__(face.Engine)
    engine.app = SimpleNamespace(get=detect)
    frames = [np.full((100, 100, 3), i + 1, np.uint8) for i in range(count)]
    template = engine.enroll(images=frames)
    query = engine.extract(image=frames[0])
    for vector in (query, template):
        assert vector.shape == (512,) and vector.dtype == np.float32
        assert np.isclose(np.linalg.norm(vector), 1)
    result = face.match(query=query, gallery={"NV01": template})
    assert result.employee_id == "NV01" and result.model == face.MODEL_ID
    assert result.threshold == 0.60
    assert face.match(query, {"NV01": template}, threshold=1.0).status == "unknown"
    with pytest.raises(face.FaceError, match="bad_image"):
        engine.extract(image=frames[0][:, :, 0])


def test_dev_threshold_uses_margin():
    enrolled = {"truth": "A", "candidate": "A", "score": 0.8}
    guest = {"truth": None, "candidate": "A", "score": 0.2}
    assert select_threshold([enrolled, guest]) == 0.50
    with pytest.raises(ValueError, match="unknown"):
        select_threshold([enrolled])


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("FACE_MODEL_CACHE", str(tmp_path))
    monkeypatch.setenv("FACE_MODEL_OFFLINE", "1")
    monkeypatch.setattr(model_cache, "_download", lambda: pytest.fail("network call"))
    return tmp_path / "buffalo_sc.zip"


def test_offline_repair_and_onnx_only(cache, monkeypatch):
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("test.onnx", b"model")
    cache.write_bytes(data.getvalue())
    monkeypatch.setattr(model_cache, "DIGEST", sha256(data.getvalue()).hexdigest())
    monkeypatch.setattr(
        model_cache, "FILES", {"test.onnx": sha256(b"model").hexdigest()}
    )
    folder = model_cache.weights()
    (folder / "test.onnx").write_bytes(b"broken")
    assert (model_cache.weights() / "test.onnx").read_bytes() == b"model"
    cache.unlink()
    assert model_cache.weights() == folder
    (folder / "extra.onnx").touch()
    with pytest.raises(RuntimeError, match="Unexpected ONNX"):
        model_cache.weights()


def test_offline_missing_or_corrupt(cache):
    with pytest.raises(RuntimeError, match="Offline"):
        model_cache.weights()
    cache.write_bytes(b"broken")
    with pytest.raises(RuntimeError, match="Offline"):
        model_cache.weights()


def test_bad_download_not_saved(cache, monkeypatch):
    monkeypatch.delenv("FACE_MODEL_OFFLINE")
    monkeypatch.setattr(model_cache, "_download", lambda: b"broken")
    with pytest.raises(RuntimeError, match="checksum"):
        model_cache.weights()
    assert not cache.exists()


@pytest.mark.skipif(
    os.getenv("RUN_OFFLINE_ADAPTER") != "1", reason="Needs backend and cached weights"
)
def test_backend_offline(monkeypatch):
    import cv2
    from app import recognizer
    from app.config import Settings

    monkeypatch.setenv("FACE_MODEL_OFFLINE", "1")
    monkeypatch.delenv("FACE_THRESHOLD", raising=False)
    assert Settings(_env_file=None).face_threshold == face.DEFAULT == 0.60
    adapter = recognizer.InsightFaceRecognizer.load()
    assert adapter.version == face.MODEL_ID
    image = cv2.imencode(".jpg", np.zeros((320, 320, 3), np.uint8))[1].tobytes()
    assert adapter.recognize(None, image).status == "no_face"

    # The service applies the cutoff. The adapter must preserve even a low score.
    vector = face.unit(np.ones(512))

    def nearest(db, query, version):
        assert version == face.MODEL_ID and query is vector
        return "NV01", 0.5999

    monkeypatch.setattr(adapter.engine, "extract", lambda frame: vector)
    monkeypatch.setattr(recognizer, "find_nearest", nearest)
    assert adapter.recognize(None, image) == recognizer.FaceResult("ok", "NV01", 0.5999)
