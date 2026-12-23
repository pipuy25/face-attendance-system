"""Separate open-set identification (1:N) and held-out pair verification (1:1)."""

import argparse
import csv
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from .face import DEFAULT, MODEL_ID, Engine, match
from .samples import DOI, archive, dataset, photo


def summarize(rows, threshold):
    known = [r for r in rows if r["truth"] is not None]
    strangers = [r for r in rows if r["truth"] is None]
    fa = sum(r["score"] >= threshold for r in strangers)
    fr = sum(r["score"] < threshold for r in known)
    wrong = sum(r["score"] >= threshold and r["truth"] != r["candidate"] for r in known)
    return {
        "threshold": threshold,
        "false_accept": fa,
        "false_reject": fr,
        "wrong_id": wrong,
        "far": fa / len(strangers) if strangers else None,
        "frr": fr / len(known) if known else None,
        "correct_known": len(known) - fr - wrong,
        "known": len(known),
        "unknown": len(strangers),
    }


def benchmark(engine, rounds=10):
    if rounds < 1:
        raise ValueError("rounds must be positive")
    enrollment, probes = dataset()
    gallery = {k: engine.enroll(v) for k, v in enrollment.items()}
    times = []
    rows = []
    for i in range(rounds):
        for truth, img in probes:
            start = perf_counter()
            result = match(engine.extract(img), gallery, 0)
            times.append((perf_counter() - start) * 1000)
            if i == 0:
                rows.append(
                    {
                        "truth": truth,
                        "candidate": result.employee_id,
                        "score": result.score,
                    }
                )
    return {
        "model": MODEL_ID,
        "source": DOI,
        "rows": rows,
        "sweep": [summarize(rows, t) for t in (0.05, 0.10, DEFAULT, 0.81, 0.85)],
        "timing": {
            "n": len(times),
            "p50_ms": float(np.percentile(times, 50)),
            "p95_ms": float(np.percentile(times, 95)),
            "queries_per_second": 1000 / float(np.mean(times)),
        },
    }


def operating_points(dev, test):
    """Most permissive cutoff satisfying each empirical FAR cap, with ties rejected."""

    def split(pairs):
        genuine = np.array([s for s, same in pairs if same], dtype=float)
        impostor = np.array([s for s, same in pairs if not same], dtype=float)
        for arr in (genuine, impostor):
            if not len(arr) or not np.isfinite(arr).all() or np.max(abs(arr)) > 1:
                raise ValueError(
                    "Need valid positive and negative scores in each split"
                )
        return genuine, impostor

    _, neg = split(dev)
    pos_test, neg_test = split(test)
    out = []
    for target in (0.001, 0.01):
        if min(len(neg), len(neg_test)) < round(1 / target):
            out.append(
                {
                    "target_far": target,
                    "status": "insufficient_negative_pairs",
                    "dev_n": len(neg),
                    "test_n": len(neg_test),
                }
            )
            continue
        boundary = np.sort(neg)[::-1][int(target * len(neg))]
        cutoff = float(np.nextafter(boundary, np.inf))
        out.append(
            {
                "target_far": target,
                "threshold": cutoff,
                "dev_far": float(np.mean(neg >= cutoff)),
                "test_far": float(np.mean(neg_test >= cutoff)),
                "test_tar": float(np.mean(pos_test >= cutoff)),
                "test_positive": len(pos_test),
                "test_negative": len(neg_test),
                "dev_negative": len(neg),
            }
        )
    return out


def london_verification(engine):
    """Disjoint identities for demo, threshold calibration and held-out verification."""
    people = archive(0)[1]
    if people != archive(3)[1] or people[:7] != tuple(f"{i:03}" for i in range(1, 8)):
        raise ValueError("Unexpected identity split")

    def pairs(group):
        front = np.stack([engine.extract(photo(p, 0)) for p in group])
        smile = np.stack([engine.extract(photo(p, 3)) for p in group])
        scores = np.clip(front @ smile.T, -1, 1)
        return [(float(scores[i, j]), i == j) for i, j in np.ndindex(scores.shape)]

    dev, test = people[7:54], people[54:]
    return {
        "protocol": "neutral_front x smiling_front, ascending ID after demo",
        "dev_people": len(dev),
        "test_people": len(test),
        "points": operating_points(pairs(dev), pairs(test)),
    }


def report_london(engine, rounds):
    report = benchmark(engine, rounds)
    # Keep per-probe predictions local to the live demo only.
    del report["rows"]
    report["verification"] = london_verification(engine)
    return report


def pairs_csv(engine, filename):
    import cv2

    path = Path(filename).resolve()
    groups = {"dev": [], "test": []}
    owners = {}
    seen = set()
    vectors = {}

    def read(rel, group):
        p = (path.parent / rel).resolve()
        if not p.is_relative_to(path.parent) or p.parent == path.parent:
            raise ValueError("Expected identity/image paths below CSV folder")
        identity = p.parent.name
        if owners.setdefault(identity, group) != group:
            raise ValueError("Identity in both splits")
        if p not in vectors:
            vectors[p] = engine.extract(
                cv2.imdecode(np.frombuffer(p.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            )
        return p, identity, vectors[p]

    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            group = r["split"]
            if group not in groups:
                raise ValueError("Expected dev or test")
            a, u, x = read(r["left"], group)
            b, v, y = read(r["right"], group)
            key = frozenset((a, b))
            if a == b or key in seen:
                raise ValueError("Repeated or identical image pair")
            seen.add(key)
            groups[group].append((float(np.clip(x @ y, -1, 1)), u == v))
    return operating_points(groups["dev"], groups["test"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pairs", type=Path, help="Consented data only. Columns: split,left,right"
    )
    parser.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()
    e = Engine()
    report = pairs_csv(e, args.pairs) if args.pairs else report_london(e, args.rounds)
    print(json.dumps(report, indent=2))
