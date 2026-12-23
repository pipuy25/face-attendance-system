"""Face Research Lab London Set v5, DeBruine & Jones. See README for consent and attribution."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

import cv2
import numpy as np

from .face import ROOT

DOI = "10.6084/m9.figshare.5047666.v5"
CACHE = ROOT / ".cache" / "london"
IDS = ("NV01", "NV02", "NV03")
# Figshare file ID, directory, pose suffix, SHA-256. Keep the order front/left/right/smile.
ARCHIVES = (
    (
        8541961,
        "neutral_front",
        "03",
        "9fe8aa6f722008edfdec2dd956572316a107590573b1239c080ae0a89d2fa001",
    ),
    (
        8545675,
        "neutral_left_3quarter",
        "02",
        "bd9868d810672cf099217fa9da6df58c3b94ef7584aa5443cd3c18ed7ec49503",
    ),
    (
        8545681,
        "neutral_right_3quarter",
        "04",
        "d2f41656824e3cc4c31c1a528059864c4dc5521383877286529c7640d8797a97",
    ),
    (
        8541964,
        "smiling_front",
        "08",
        "69d3d80023345e358b9a5eac47ad9481dbb98985c84b5c56214b149f05690fca",
    ),
)


def fetch(file_id, expected):
    """Use only pinned archives. Never extract arbitrary ZIP members onto disk."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{file_id}.zip"
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == expected:
        return path
    url = f"https://ndownloader.figshare.com/files/{file_id}"
    with urlopen(url, timeout=90) as response:
        data = response.read(56_000_000)
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Invalid checksum for Figshare file {file_id}")
    with NamedTemporaryFile(dir=CACHE, delete=False) as out:
        tmp = Path(out.name)
        out.write(data)
    tmp.replace(path)
    return path


@lru_cache(maxsize=4)
def archive(pose):
    file_id, folder, suffix, digest = ARCHIVES[pose]
    path = fetch(file_id, digest)
    with ZipFile(path) as z:
        people = sorted(
            Path(n).stem.split("_")[0]
            for n in z.namelist()
            if n.startswith(folder + "/") and n.endswith("_" + suffix + ".jpg")
        )
    if len(set(people)) != 102 or len(people) != 102:
        raise ValueError("Unexpected participant count")
    return path, tuple(people)


def jpeg(person, pose):
    path, people = archive(pose)
    if person not in people:
        raise ValueError("Unknown participant code")
    _, folder, suffix, _ = ARCHIVES[pose]
    with ZipFile(path) as z:
        return z.read(f"{folder}/{person}_{suffix}.jpg")


def photo(person, pose):
    return cv2.imdecode(np.frombuffer(jpeg(person, pose), np.uint8), cv2.IMREAD_COLOR)


@lru_cache(maxsize=1)
def demo_photos():
    # First three rows are references + query. Last row contains four unseen people.
    return tuple(
        tuple(jpeg(f"{person:03}", pose) for pose in range(4)) for person in range(1, 4)
    ) + (tuple(jpeg(f"{person:03}", 3) for person in range(4, 8)),)


def dataset():
    rows = [
        [cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) for raw in row]
        for row in demo_photos()
    ]
    enrollment = {k: row[:3] for k, row in zip(IDS, rows)}
    probes = [(k, row[3]) for k, row in zip(IDS, rows)] + [(None, x) for x in rows[3]]
    return enrollment, probes
