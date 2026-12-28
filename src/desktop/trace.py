"""A sign as echoes of the hands along the path that they took, small enough to keep."""
import numpy as np

from config import N_HAND
from desktop.detector import HANDS
from features import normalize_sequence, resample

ECHOES = 5
BONES = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17))


def _smooth(points):
    """Each point as the mean of its neighbours, so that the tracker's small shakes disappear."""
    out = []
    for i, p in enumerate(points):
        near = [q for q in points[max(i - 2, 0):i + 3] if q]
        out.append([round(sum(q[axis] for q in near) / len(near)) for axis in (0, 1)] if p else None)
    return out


def trace_of(frames):
    """For the left and the right hand: the path of the index finger in 32 steps, and the whole hand at up to 5 moments."""
    frames = np.stack(frames)
    steps = resample(normalize_sequence(frames[..., :2], frames[..., 2] > 0))
    hands = []
    for start in HANDS:
        def at(step, point, start=start):
            x, y, present = steps[step, start + point]
            return [round(float(x) * 100), round(float(y) * 100)] if present else None
        seen = [i for i in range(len(steps)) if steps[i, start, 2]]
        moments = sorted({seen[int((k + 0.5) * (len(seen) - 1) / ECHOES + 0.5)] for k in range(ECHOES)}) if seen else []
        hands.append({"path": _smooth([at(i, 8) for i in range(len(steps))]),
                      "echoes": [{"step": i, "points": [at(i, p) for p in range(N_HAND)]} for i in moments]})
    return hands
