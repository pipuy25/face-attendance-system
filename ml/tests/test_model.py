"""Integration with the actual ONNX files. Opt in to download in a clean checkout."""

import base64
import os

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from ml.demo import app
from ml.face import FaceError, match
from ml.samples import dataset

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_FACE_MODEL") != "1",
    reason="Set RUN_FACE_MODEL=1 to use ONNX weights",
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_real_vectors(client):
    refs, probes = dataset()
    e = app.state.engine
    gallery = {k: e.enroll(v) for k, v in refs.items()}
    for v in gallery.values():
        assert v.shape == (512,) and np.isclose(np.linalg.norm(v), 1)
    for truth, img in probes:
        assert match(e.extract(img), gallery).employee_id == truth


def test_no_face(client):
    with pytest.raises(FaceError, match="no_face"):
        app.state.engine.extract(np.zeros((300, 300, 3), np.uint8))


def test_two_faces(client):
    refs, _ = dataset()
    with pytest.raises(FaceError, match="multiple_faces"):
        app.state.engine.extract(np.hstack([refs["NV01"][0], refs["NV01"][1]]))


def test_demo(client):
    assert client.get("/").status_code == 200
    data = client.get("/sample").json()
    assert len(data["rows"]) == 7
    assert data["sweep"][0]["false_accept"] == 3
    assert data["sweep"][3]["false_reject"] == 1


def test_consent(client):
    content = {"images": ["bad"] * 4, "consent": False}
    assert client.post("/verify", json=content).status_code == 403
    content["consent"] = True
    assert (
        client.post(
            "/verify", json=content, headers={"origin": "https://example.org"}
        ).status_code
        == 403
    )
    assert client.post("/verify", json=content).json()["detail"] == "bad_image"


def test_upload(client):
    refs, probes = dataset()

    def encode(img):
        return base64.b64encode(cv2.imencode(".jpg", img)[1]).decode()

    images = list(map(encode, refs["NV01"] + [probes[0][1]]))
    payload = {"consent": True, "images": images}
    response = client.post("/verify", json=payload).json()
    assert response["score"] > 0.7 and set(response) == {"ms", "score"}
    images[-1] = images[0]
    assert client.post("/verify", json=payload).json()["detail"] == "same_probe"
