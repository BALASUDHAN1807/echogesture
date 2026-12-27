"""Writes reference.json: made-up points, and what the Python code makes of them. The browser tests must get the same.

    python web/tests/make_reference.py      (needs src/requirements.txt)
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from features import normalize_sequence, resample, to_model_input  # noqa: E402
from main import predict_from_features  # noqa: E402

rng = np.random.default_rng(7)


def clip(length, missing, shoulders=True):
    """A body that drifts about, with some points missing. Not a real person."""
    body = rng.random((49, 2)) * 0.5 + 0.25
    body[1], body[2] = (0.62, 0.4), (0.38, 0.43)
    points = body[None] + np.cumsum(rng.normal(0, 0.012, (length, 49, 2)), 0)
    seen = rng.random((length, 49)) > missing
    if not shoulders:
        seen[:, 1] = False
    return np.round((points.astype(np.float32) * seen[..., None]).astype(np.float64), 6).astype(np.float32), seen


clips = {"41 frames with gaps": (41, 0.2), "no shoulders": (20, 0.1, False), "one frame": (1, 0), "64 frames": (64, 0.05)}
cases = []
for name, settings in clips.items():
    points, seen = clip(*settings)
    x = to_model_input(resample(normalize_sequence(points, seen)))
    chances, _ = predict_from_features(x)
    cases.append({
        "name": name,
        "frames": [[round(float(v), 6) for v in np.concatenate([p, s[:, None]], 1).ravel()] for p, s in zip(points, seen)],
        "input": [round(float(v), 4) for v in x[::5].ravel()],
        "top": int(chances.argmax()),
        "chance": round(float(chances.max()), 4),
    })
(HERE / "reference.json").write_text(json.dumps(cases, separators=(",", ":")))
