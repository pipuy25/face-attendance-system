"""Read synthetic grid by row. Only slots 0..2 of each identity are used to enroll."""

import cv2
import numpy as np

from .face import ROOT

SHEET = ROOT / "assets" / "synthetic.png"
IDS = ("NV01", "NV02", "NV03")


def dataset():
    frame = cv2.imdecode(np.frombuffer(SHEET.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    rows = [np.array_split(row, 4, axis=1) for row in np.array_split(frame, 4)]
    enrollment = {k: row[:3] for k, row in zip(IDS, rows)}
    probes = [(k, row[3]) for k, row in zip(IDS, rows)] + [(None, x) for x in rows[3]]
    return enrollment, probes
