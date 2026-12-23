import numpy as np
import pytest

from ml.evaluate import operating_points, pairs_csv, summarize
from ml.face import Engine, FaceError, decide, match, unit

a, b = np.eye(2, 512, dtype=np.float32)


@pytest.mark.parametrize(
    "v", [np.zeros(512), [1], np.full(512, np.inf), np.full(512, np.nan)]
)
def test_bad_vectors(v):
    with pytest.raises(FaceError, match="bad_vector"):
        unit(v)


def test_cosine():
    assert match(b * 10, {"a": a, "b": b * 2}).employee_id == "b"
    assert match(-b, {"b": b}).employee_id is None
    assert decide("x", 0.7, 0.7).status == "match"
    assert decide("x", 0.699999, 0.7).status == "unknown"


@pytest.mark.parametrize("t", [-0.1, 1.1, np.nan])
def test_cutoffs(t):
    with pytest.raises(FaceError, match="bad_threshold"):
        decide("x", 0.5, t)


def test_empty():
    with pytest.raises(FaceError, match="empty_gallery"):
        match(a, {})


@pytest.mark.parametrize(
    ("imgs", "code"),
    [
        ([a, b], "need_3_to_5"),
        ([a] * 6, "need_3_to_5"),
        ([a] * 3, "duplicate"),
        ([a, b, unit(a + b)], "inconsistent"),
    ],
)
def test_enroll_checks(imgs, code):
    e = Engine.__new__(Engine)
    e.extract = unit
    with pytest.raises(FaceError, match=code):
        e.enroll(imgs)


def test_summary():
    rows = [
        {"truth": truth, "candidate": "A", "score": s}
        for s, truth in [(0.8, "A"), (0.8, "B"), (0.6, "B"), (0.8, None), (0.3, None)]
    ]
    r = summarize(rows, 0.7)
    assert (
        r["far"] == 0.5
        and r["frr"] == 1 / 3
        and r["wrong_id"] == 1
        and r["correct_known"] == 1
    )
    assert summarize([], 0.7)["frr"] is None


def test_small_sample():
    tiny = [(0.2, False), (0.9, True)]
    assert all(
        t["status"] == "insufficient_negative_pairs"
        for t in operating_points(tiny, tiny)
    )


def test_pair_calibration():
    dev = [(0.3, False)] * 990 + [(0.5, False)] * 9 + [(0.8, False), (0.9, True)]
    test = [(0.4, False)] * 1000 + [(0.4, True), (0.7, True)]
    strict, loose = operating_points(dev, test)
    assert strict["dev_far"] == 0.001 and loose["dev_far"] == 0.01
    assert strict["test_far"] == 0 and strict["test_tar"] == 0.5
    assert loose["test_far"] == 1 and loose["test_tar"] == 1


def test_leakage(tmp_path):
    class Echo:
        def extract(self, _):
            return a

    (tmp_path / "A").mkdir()
    for i in range(3):
        (tmp_path / f"A/{i}.png").write_bytes(b"fake")
    f = tmp_path / "pairs.csv"
    f.write_text("split,left,right\ndev,A/0.png,A/1.png\ntest,A/1.png,A/2.png\n")
    with pytest.raises(ValueError, match="both splits"):
        pairs_csv(Echo(), f)


def test_cache_integrity(tmp_path, monkeypatch):
    from hashlib import sha256
    from io import BytesIO

    from ml import samples

    monkeypatch.setattr(samples, "CACHE", tmp_path)
    (tmp_path / "123.zip").write_bytes(b"corrupt")
    monkeypatch.setattr(samples, "urlopen", lambda *a, **k: BytesIO(b"wrong"))
    digest = sha256(b"valid").hexdigest()
    with pytest.raises(ValueError, match="checksum"):
        samples.fetch(123, digest)
    monkeypatch.setattr(samples, "urlopen", lambda *a, **k: BytesIO(b"valid"))
    assert samples.fetch(123, digest).read_bytes() == b"valid"
    monkeypatch.setattr(samples, "urlopen", None)
    assert samples.fetch(123, digest).read_bytes() == b"valid"
