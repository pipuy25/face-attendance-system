"""Integration with the actual ONNX files. Opt in to download in a clean checkout."""

import base64
import os

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from ml.demo import app
from ml.evaluate import london_verification
from ml.face import FaceError, match
from ml.samples import DOI, dataset, demo_photos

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


def test_interface(client):
    page = client.get("/").text
    for path, mime in [
        ("/face-lab.css", "text/css"),
        ("/face-lab.js", "text/javascript"),
    ]:
        assert path in page
        asset = client.get(path)
        assert asset.status_code == 200
        assert asset.headers["content-type"].startswith(mime)
        assert asset.headers["cache-control"] == "no-store"
    assert client.get("/.cache/london/8541961.zip").status_code == 404
    assert client.get("/face.py").status_code == 404


def test_demo(client):
    assert client.get("/").status_code == 200
    data = client.get("/sample").json()
    assert data["source"] == DOI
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


def test_portraits(client):
    assert client.get("/portrait/4/0").status_code == 404
    assert client.get("/portrait/0/-1").status_code == 404
    unique = set()
    for i, row in enumerate(demo_photos()):
        for j, original in enumerate(row):
            r = client.get(f"/portrait/{i}/{j}")
            assert r.headers["content-type"] == "image/jpeg"
            assert r.headers["cache-control"] == "no-store"
            assert r.content == original
            unique.add(original)
    assert len(unique) == 16


def test_london_verification(client):
    result = london_verification(app.state.engine)
    assert (result["dev_people"], result["test_people"]) == (47, 48)
    for point in result["points"]:
        assert point["dev_negative"] == 2162 and point["test_negative"] == 2256
        assert point["test_positive"] == 48
        assert point["dev_far"] <= point["target_far"]
        assert 0 <= point["test_tar"] <= 1 and 0 <= point["test_far"] <= 1
