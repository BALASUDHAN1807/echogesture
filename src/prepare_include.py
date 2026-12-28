"""Turn the INCLUDE (Indian Sign Language) hand points into this project's landmark format.

Source: INCLUDE.zip from https://zenodo.org/records/6674324 (663 MB, CC BY 4.0). MediaPipe Holistic points for
the INCLUDE videos of IIT Madras and AI4Bharat, made by the OpenHands project.

    python prepare_include.py INCLUDE.zip include_small.npz

Reads the zip directly and needs only numpy. The result is a small file with one entry for each video:
X [videos, frames, 49, 3] as x, y, present; L = frames in each; path = "Category/Word/Video" for the train/test lists.
"""
import io
import pickle
import shutil
import sys
import tempfile
import zipfile
from pathlib import PurePosixPath

import numpy as np

from config import N_POINTS, POSE_IDX, POSE_VIS_MIN
from features import normalize_sequence, resample

MAX_FRAMES = 64           # twice what the model reads, so training can still vary the speed
MOVED = [*POSE_IDX, *range(33, 75)]      # in the source: 33 body points, 21 left hand, 21 right hand


class NumbersOnly(pickle.Unpickler):
    """A pickle file can run code when it is opened. This one may only build numpy arrays."""

    def find_class(self, module, name):
        if (module.replace("numpy._core", "numpy.core"), name) in {
            ("numpy.core.multiarray", "_reconstruct"), ("numpy.core.multiarray", "scalar"),
            ("numpy.core.numeric", "_frombuffer"), ("numpy", "ndarray"), ("numpy", "dtype")}:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"not allowed in a points file: {module}.{name}")


def convert(raw):
    """One video: {"keypoints" [frames, 75, 3], "confidences" [frames, 75], "vid_shape" (height, width)} -> [up to 64, 49, 3].

    The makers mixed up the two sides: x was multiplied by the height of the video and y by its width. Used as they are,
    the points show people 3.2 times too tall, so both are first turned back into shares of the picture.
    """
    d = NumbersOnly(io.BytesIO(raw)).load()
    points, sure = np.asarray(d["keypoints"], np.float32), np.asarray(d["confidences"], np.float32)
    if points.ndim != 3 or points.shape[1] != 75 or not len(points):
        raise ValueError(f"unexpected shape {points.shape}")
    height, width = (float(v) for v in d["vid_shape"])
    pts = points[:, MOVED, :2] / np.array([height, width], np.float32) * np.array([width / height, 1], np.float32)
    mask = np.concatenate([sure[:, POSE_IDX] >= POSE_VIS_MIN, sure[:, 33:] > 0], axis=1)
    pts[~mask] = 0
    seq = normalize_sequence(pts, mask)
    return resample(seq, MAX_FRAMES) if len(seq) > MAX_FRAMES else seq


def open_points(source):
    """The points are in a second zip inside the downloaded one."""
    z = zipfile.ZipFile(source)
    inner = [n for n in z.namelist() if n.endswith("Pose_Signs.zip")]
    if not inner:
        return z
    unpacked = tempfile.TemporaryFile()      # jumping around inside a zip in a zip is very slow
    with z.open(inner[0]) as part:
        shutil.copyfileobj(part, unpacked)
    return zipfile.ZipFile(unpacked)


def main(source, target):
    seqs, paths, bad = [], [], []
    with open_points(source) as z:
        names = sorted(n for n in z.namelist() if n.endswith(".pkl") and "__MACOSX" not in n)
        for i, name in enumerate(names, 1):
            try:
                seq = convert(z.read(name))
                if not seq[..., 2].any():
                    raise ValueError("no person in it")
                seqs.append(seq)
                parts = PurePosixPath(name).with_suffix("").parts      # Pose_Signs/Category/Word/(extra/)Video
                paths.append("/".join(parts[parts.index("Pose_Signs") + 1 :] if "Pose_Signs" in parts else parts[-3:]))
            except (ValueError, KeyError, pickle.UnpicklingError) as e:
                bad.append(f"{name}: {e}")
            if i % 200 == 0 or i == len(names):
                print(f"{i} of {len(names)} videos", flush=True)
    if not seqs:
        sys.exit("No points files (.pkl) could be read from this zip. " + "; ".join(bad[:3]))
    L = np.array([len(s) for s in seqs])
    X = np.zeros((len(seqs), L.max(), N_POINTS, 3), np.float16)
    for i, s in enumerate(seqs):
        X[i, : len(s)] = s
    np.savez_compressed(target, X=X, L=L, path=np.array(paths))
    print(f"Saved {len(seqs)} videos of {len({p.split('/')[1] for p in paths})} words in {target}. Could not read {len(bad)}.", *bad[:10], sep="\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Use: python prepare_include.py INCLUDE.zip include_small.npz")
    main(*sys.argv[1:])
