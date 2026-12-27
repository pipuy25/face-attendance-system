"""Compare exact cosine search on disposable localhost services with synthetic data."""

import json
from time import perf_counter_ns
from uuid import uuid4

import httpx
import numpy as np
import psycopg

from .face import DEFAULT, EMBEDDING_DIM


def vectors(rng, count):
    matrix = rng.standard_normal((count, EMBEDDING_DIM), dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def compare(db, client, size):
    rng = np.random.default_rng(49616)
    gallery = vectors(rng, size)
    directions = vectors(rng, 100)
    refs = gallery[:100]
    directions -= (directions * refs).sum(axis=1, keepdims=True) * refs
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    # Exercise both sides of the cutoff, plus unrelated probes.
    scores = np.tile([0.59, 0.61, 0.75, 0.90], 25).astype(np.float32)[:, None]
    probes = np.vstack(
        [scores * refs + np.sqrt(1 - scores**2) * directions, vectors(rng, 100)]
    )
    expected = probes @ gallery.T
    rows = gallery.tolist()
    db.execute("TRUNCATE pg_temp.samples")
    with db.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO pg_temp.samples VALUES (%s, %s::vector)",
            [(i, json.dumps(v)) for i, v in enumerate(rows)],
        )
    path = "/collections/face_test_" + uuid4().hex
    client.put(
        path, json={"vectors": {"size": EMBEDDING_DIM, "distance": "Cosine"}}
    ).raise_for_status()

    def pgvector(query):
        return db.execute(
            "SELECT id, 1 - (embedding <=> %s::vector) AS score FROM pg_temp.samples ORDER BY score DESC LIMIT 1",
            (json.dumps(query),),
        ).fetchone()

    def qdrant(query):
        response = client.post(
            path + "/points/query",
            json={
                "query": query,
                "limit": 1,
                "params": {"exact": True},
                "with_payload": False,
                "with_vector": False,
            },
        )
        hit = response.raise_for_status().json()["result"]["points"][0]
        return hit["id"], hit["score"]

    try:
        for start in range(0, size, 100):
            points = [
                {"id": i, "vector": rows[i]}
                for i in range(start, min(size, start + 100))
            ]
            client.put(
                path + "/points?wait=true", json={"points": points}
            ).raise_for_status()
        queries = probes.tolist()
        methods = (pgvector, qdrant)
        timings = {fn: [] for fn in methods}
        errors = {fn: [] for fn in methods}
        for query in queries[:20]:
            for fn in methods:
                fn(query)
        for i, query in enumerate(queries):
            best = int(expected[i].argmax())
            reference = float(expected[i, best])
            for fn in methods if i % 2 == 0 else methods[::-1]:
                begin = perf_counter_ns()
                index, score = fn(query)
                timings[fn].append((perf_counter_ns() - begin) / 1e6)
                if index != best or (score >= DEFAULT) != (reference >= DEFAULT):
                    raise ValueError(
                        f"{fn.__name__} disagrees with reference at probe {i}"
                    )
                errors[fn].append(abs(score - reference))
        for fn in methods:
            print(
                json.dumps(
                    {
                        "engine": fn.__name__,
                        "size": size,
                        "matched_reference": len(queries),
                        "max_error": max(errors[fn]),
                        "p50_ms": round(float(np.median(timings[fn])), 4),
                        "p95_ms": round(float(np.percentile(timings[fn], 95)), 4),
                    }
                )
            )
    finally:
        client.delete(path).raise_for_status()


def main():
    with (
        psycopg.connect(
            host="127.0.0.1",
            port=5432,
            user="postgres",
            dbname="vector_test",
            autocommit=True,
        ) as db,
        httpx.Client(
            base_url="http://127.0.0.1:6333", timeout=30, trust_env=False
        ) as client,
    ):
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute(
            "CREATE TEMP TABLE samples (id int PRIMARY KEY, embedding vector(512))"
        )
        print(
            db.execute(
                "SELECT version(), extversion FROM pg_extension WHERE extname='vector'"
            ).fetchone(),
            client.get("/").raise_for_status().json()["version"],
        )
        for size in (100, 1000):
            compare(db, client, size)


if __name__ == "__main__":
    main()
