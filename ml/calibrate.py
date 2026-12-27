"""Calibrate open-set attendance (1:N), independently of pair verification (1:1)."""

import json
from collections import Counter

from .evaluate import summarize
from .face import DEFAULT, MODEL_ID, Engine, FaceError, match
from .samples import DOI, archive, photo

GRID = tuple(n / 100 for n in range(30, 91, 5))


def cohorts():
    people = archive(0)[1]
    if any(archive(i)[1] != people for i in (1, 2, 3)) or people[:7] != tuple(
        f"{i:03}" for i in range(1, 8)
    ):
        raise ValueError("Inconsistent London Set IDs")
    return people[7:54], people[54:]


def collect(engine, group):
    """First 24 identities enroll. Never relabel failed enrollments as guests."""
    gallery = {}
    failures = Counter()
    for code in group[:24]:
        try:
            gallery[code] = engine.enroll([photo(code, i) for i in range(3)])
        except FaceError as exc:
            failures[f"enroll_{exc}"] += 1
    rows = []
    for index, code in enumerate(group):
        if index < 24 and code not in gallery:
            continue
        try:
            vector = engine.extract(photo(code, 3))
        except FaceError as exc:
            failures[f"probe_{exc}"] += 1
            continue
        # Keep the nearest score before applying the threshold, like pgvector.
        result = match(vector, gallery, threshold=0.0)
        rows.append(
            {
                "truth": code if index < 24 else None,
                "candidate": result.employee_id,
                "score": result.score,
            }
        )
    return rows, dict(failures)


def select_threshold(dev):
    """Prefer fewer wrongful admissions, then fewer rejects, then a wider margin."""
    if not any(r["truth"] is None for r in dev) or not any(
        r["truth"] is not None for r in dev
    ):
        raise ValueError("Need enrolled and unknown probes for calibration")

    def rank(t):
        stats = summarize(dev, t)
        margin = min(abs(row["score"] - t) for row in dev)
        return (
            stats["false_accept"] + stats["wrong_id"],
            stats["false_reject"],
            -margin,
            -t,
        )

    return min(GRID, key=rank)


def calibrate(engine):
    dev_ids, test_ids = cohorts()
    dev, dev_errors = collect(engine, dev_ids)
    chosen = select_threshold(dev)
    test, test_errors = collect(engine, test_ids)
    return {
        "source": DOI,
        "model": MODEL_ID,
        "protocol": "1:N, 3 neutral views per template, frontal smile probes",
        "dev_grid_choice": chosen,
        "configured_threshold": DEFAULT,
        "dev": {
            "people": len(dev_ids),
            "failures": dev_errors,
            "sweep": [
                {
                    **summarize(dev, t),
                    "margin": round(min(abs(row["score"] - t) for row in dev), 6),
                }
                for t in GRID
            ],
        },
        "test": {
            "people": len(test_ids),
            "failures": test_errors,
            "configured": summarize(test, DEFAULT),
            "baselines": [summarize(test, t) for t in (0.50, 0.70)],
        },
    }


if __name__ == "__main__":
    print(json.dumps(calibrate(Engine()), indent=2))
