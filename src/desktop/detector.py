"""Decides when a sign starts and ends in live video.

A sign starts when a hand comes up, and ends when the hands go down, leave the picture or stop moving.
"""
import numpy as np

from config import L_HAND, R_HAND

HANDS = (L_HAND.start, R_HAND.start)
RAISED = 1.5            # a hand counts as up when its wrist is less than this many shoulder widths below the shoulders
# Slower than this is standing still, in shoulder widths per second. Fingers get more room, because the tracker shakes a little there
STILL_WRIST, STILL_FINGER = 0.35, 0.45
TIPS = [4, 8, 12, 16, 20]
START, DOWN, STILL, BEFORE, SHORTEST, LONGEST = 0.12, 0.45, 0.9, 0.25, 0.35, 5.0        # seconds


def _read_hands(frame):
    """For each hand its wrist and fingertips, measured from the shoulders, and whether the hand is up. None if not seen."""
    left, right = frame[1], frame[2]
    shoulders = left[2] > 0 and right[2] > 0
    width = max(np.hypot(*(left - right)[:2]), 0.05) if shoulders else 0.35
    top = (left[1] + right[1]) / 2 if shoulders else 0.0
    hands = []
    for start in HANDS:
        if not frame[start, 2]:
            hands.append(None)
            continue
        points = (frame[[start] + [start + t for t in TIPS], :2] - (0, top)) / width
        hands.append((points, bool(not shoulders or points[0, 1] < RAISED)))
    return hands


def _has_moved(hand, before, seconds):
    """Whether a hand moved between two pictures. Some signs, like "no", move only the fingers."""
    if before is None:
        return True
    speed = np.hypot(*(hand[0] - before[0]).T) / seconds
    return speed[0] > STILL_WRIST or (speed[1:] > STILL_FINGER).sum() >= 2


class SignDetector:
    def __init__(self):
        self.signing = False
        self._recent = []       # (time, frame) of the last moments before a sign starts
        self._sign = []
        self._up_since = None
        self._began = self._last_up = self._last_move = 0.0
        self._last = None       # (time, hands) of the picture before

    def push(self, frame, time):
        """Gives "start" when a sign begins, the list of its frames when it ends, and None in between. ``time`` is in seconds."""
        hands = _read_hands(frame)
        up = any(hand and hand[1] for hand in hands)
        if self._last:
            seconds = max(time - self._last[0], 1e-6)
            if any(hand and hand[1] and _has_moved(hand, before, seconds) for hand, before in zip(hands, self._last[1])):
                self._last_move = time
        self._last = (time, hands)
        if up:
            self._last_up = time
            self._up_since = time if self._up_since is None else self._up_since
        else:
            self._up_since = None

        if not self.signing:
            self._recent.append((time, frame))
            if up and time - self._up_since >= START and self._last_move >= self._up_since:
                self.signing = True
                self._began = self._up_since
                self._sign = [r for r in self._recent if r[0] >= self._up_since - BEFORE]
                self._recent = []
                return "start"
            self._recent = [r for r in self._recent if time - r[0] <= 1.5]
            return None

        self._sign.append((time, frame))
        if time - self._last_up >= DOWN:
            return self._stop(self._last_up + BEFORE)
        if time - self._last_move >= STILL:
            return self._stop(self._last_move + BEFORE)
        if time - self._sign[0][0] >= LONGEST:
            return self._stop(time)
        return None

    def _stop(self, end):
        """Ends the sign. Gives its frames, or an empty list when it was too short to be a sign."""
        frames = [frame for time, frame in self._sign if time <= end]
        self.signing = False
        self._sign = []
        self._up_since = None
        return frames if len(frames) > 1 and self._last_up - self._began >= SHORTEST else []


def hand_seen(frames):
    return any(frame[start, 2] for frame in frames for start in HANDS)


def advice(frames):
    """What to tell someone when the app could not read a sign, from what the camera saw."""
    if not len(frames):
        return "That was very quick. Sign a little slower."
    seen = np.stack(frames)[..., 2] > 0
    if (seen[:, 1] & seen[:, 2]).mean() < 0.6:
        return "Move back a little, so the camera sees both shoulders."
    if (seen[:, HANDS[0]] | seen[:, HANDS[1]]).mean() < 0.5:
        return "Keep your hands inside the picture and try brighter light."
    if len(frames) < 8:
        return "This computer is a bit slow, so sign more slowly."
    return "Start with your hands down, make the sign once, then lower them."
