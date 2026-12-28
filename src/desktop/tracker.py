"""Finds the body and hand points in one picture after another, and reads signs from them.

A frame is an array [49, 3]: x, y and present (0 or 1) for 7 body points, 21 points of the signer's left hand and 21
of the right hand. x is multiplied by the picture's width / height.
"""
import numpy as np

from features import _get_holistic, normalize_sequence, points_in, resample, to_model_input
from main import predict_from_features


class Tracker:
    def __init__(self):
        self._holistic = _get_holistic()        # the same settings as in training

    def read(self, rgb):
        """One picture [height, width, 3] in RGB -> a frame."""
        height, width = rgb.shape[:2]
        points, mask = points_in(self._holistic.process(rgb), width / height)
        return np.concatenate([points, mask[:, None]], 1).astype(np.float32)

    def reset(self):
        """Forget the person in the last picture. Needed before another video."""
        self._holistic.reset()


def guess(frames, language):
    """The words from most to least likely, each as (word, chance from 0 to 1)."""
    frames = np.stack(frames)
    chances, _ = predict_from_features(to_model_input(resample(normalize_sequence(frames[..., :2], frames[..., 2] > 0))), language.model)
    return [(language.words[i], float(chances[i])) for i in np.argsort(-chances)]
