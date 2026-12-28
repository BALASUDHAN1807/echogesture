"""The INCLUDE points must end up in the same shape as the points that the app's camera gives."""
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from features import normalize_sequence  # noqa: E402
from prepare_include import MOVED, convert  # noqa: E402

H, W = 1080, 1920


def test_people_are_not_stretched():
    share = np.random.default_rng(0).uniform(0.3, 0.7, (40, 75, 2)).astype(np.float32)      # places as shares of the picture
    share[:, 11], share[:, 12] = (0.57, 0.40), (0.43, 0.42)      # shoulders, a little tilted
    stored = np.dstack([share * [H, W], np.zeros((40, 75))])      # as in the download: the sides are mixed up
    got = convert(pickle.dumps({"keypoints": stored, "confidences": np.ones((40, 75)), "vid_shape": (H, W)}))
    camera = share[:, MOVED] * np.array([W / H, 1], np.float32)      # what src/features.py and web/js/features.js make of it
    np.testing.assert_allclose(got, normalize_sequence(camera, np.ones((40, 49), bool)), atol=1e-3)
